# +======================================================================================+
# |                                                                                      |
# |    ____    ___   _   _      _     ____      ____     _     ___    ___     _          |
# |   / ___|  / _ \ | | | |    / \   |  _ \     |___ \  / |   / _ \  / _ \   / |         |
# |   \___ \ | | | || | | |   / _ \  | | | |      __) | | |  | | | || | | |  | |         |
# |    ___) || |_| || |_| |  / ___ \ | |_| |     / __/  | |  | |_| || |_| |  | |         |
# |   |____/  \__\_\ \___/  /_/   \_\|____/     |_____| |_|   \___/  \___/   |_|         |
# |                                                                                      |
# +======================================================================================+
#
# =============================================================================
# RADAR DE EXPANSAO - INFRA: DISPARADOR HTTP INTERNO DO CONTAINER radar-etl
# =============================================================================
#
# OBJETIVO: deixar o n8n disparar os scripts Python (cenario A) com um no
#           HTTP Request, sem expor nada para fora da rede Docker.
# ENTRADA:  POST /rodar/cenario-a  -> carga incremental da bronze + transformacao
#                                      ASSINCRONO: devolve 202 + job_id na hora;
#                                      o resultado sai em GET /job/<id> (polling)
#           POST /rodar/cenario-a-diario -> job diario leve: so a fonte BCB
#                                      (Selic/dolar + IPCA mensal) + transformacao
#                                      (sincrono: job curto, ~1 min)
#           POST /rodar/transformar -> so a transformacao (cenario B, que ja
#                                      esta com a trava de carga do banco; sincrono)
#           GET  /job/<id>          -> estado e resultado de um job assincrono
#           GET  /saude             -> livre | ocupado (sem token)
#           Os POST e GET /job exigem o header X-Radar-Token igual a RADAR_ETL_TOKEN.
# SAIDA:    JSON com status, duracao, codigo de saida de cada etapa, resumo de
#           bronze.execucao da rodada e o fim da saida dos scripts.
#           HTTP 200 sucesso | 202 job aceito (assincrono) | 409 ocupado ou
#           trava | 500 erro | 401 token | 429 muitos disparos.
#           Log completo de cada execucao em /logs (as ultimas MAX_LOGS).
#
# TRAVAS (nenhuma etapa A ou B roda em paralelo):
#   1. trava local: um job por vez neste container (o segundo recebe 409 na hora)
#   2. trava do banco (bronze.trava_carga), renovada a cada minuto enquanto o job roda
#   3. o cenario A pega a trava antes da ingestao e a mantem ate o fim da transformacao
#   4. /rodar/transformar so roda se a trava estiver com o cenario B ('n8n')
#
# So biblioteca padrao + o codigo do projeto montado em /app.
# COMO RODAR: python disparador.py   (dentro do container; ver compose.yml)
# =============================================================================

# ============================== CONFIG ==============================
PORTA = 9000
DIR_APP = "/app"                       # codigo do projeto (somente leitura)
DIR_LOGS = "/logs"                     # um arquivo por execucao
MAX_LOGS = 60                          # quantos logs de execucao guardar
TIMEOUT_ETAPA_SEGUNDOS = 30 * 60       # cada script tem ate 30 min
LINHAS_SAIDA_RESPOSTA = 40             # fim da saida que volta no JSON
ORIGEM_CENARIO_B = "n8n"
TRAVA_HEARTBEAT_SEGUNDOS = 60
RATE_LIMITE_POST = 30                  # por IP, em uma janela de um minuto
RATE_JANELA_SEGUNDOS = 60
MAX_JOBS_REGISTRO = 50                 # jobs assincronos consultaveis em GET /job/<id>
CMD_CARGA = ["python", "-m", "src.ingestao.carga_incremental", "--disparado-por", "agenda_n8n"]
# job diario leve: so o BCB (janela ~35 dias), para a janela de 30 dias nao congelar
CMD_CARGA_DIARIA = ["python", "-m", "src.ingestao.carga_incremental", "--fonte", "bcb", "--disparado-por", "agenda_n8n"]
CMD_TRANSFORMAR = ["python", "-m", "src.transformacao.executar"]
# ====================================================================

import hmac
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, DIR_APP)
from src.ingestao.comum import (
    conectar,
    pegar_trava,
    renovar_trava,
    soltar_trava,
)  # noqa: E402

TOKEN = os.environ.get("RADAR_ETL_TOKEN", "")
TRAVA_LOCAL = threading.Lock()
RATE_LOCK = threading.Lock()
POSTS_POR_IP: dict[str, list[float]] = {}


def agora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def registrar(msg: str) -> None:
    """Linha curta no docker logs."""
    print(f"{agora()} {msg}", flush=True)


def commit_do_codigo() -> str:
    """Commit do clone montado em /app (sem precisar do git no container)."""
    git = Path(DIR_APP, ".git")
    try:
        head = (git / "HEAD").read_text().strip()
        if not head.startswith("ref: "):
            return head[:12]
        ref = head[5:]
        arquivo = git / ref
        if arquivo.exists():
            return arquivo.read_text().strip()[:12]
        for linha in (git / "packed-refs").read_text().splitlines():
            if linha.endswith(" " + ref):
                return linha.split()[0][:12]
    except OSError:
        pass
    return "desconhecido"


def rodar_etapa(cmd: list, log, env_extra: dict[str, str] | None = None) -> dict:
    """Roda um script do projeto e devolve codigo de saida, duracao e saida."""
    inicio = time.monotonic()
    log.write(f"\n===== {agora()} $ {' '.join(cmd)}\n")
    try:
        proc = subprocess.run(
            cmd, cwd=DIR_APP, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=TIMEOUT_ETAPA_SEGUNDOS,
            env={**os.environ, "PYTHONUNBUFFERED": "1", **(env_extra or {})},
        )
        codigo, saida = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired as erro:
        codigo = -1
        partes = [p.decode("utf-8", "replace") if isinstance(p, bytes) else (p or "")
                  for p in (erro.stdout, erro.stderr)]
        saida = "".join(partes) + f"\nTEMPO ESGOTADO ({TIMEOUT_ETAPA_SEGUNDOS} s)"
    log.write(saida)
    log.write(f"\n===== codigo de saida {codigo}\n")
    return {"comando": " ".join(cmd[2:3]), "codigo_saida": codigo,
            "duracao_s": round(time.monotonic() - inicio, 1), "_saida": saida}


def resumo_bronze(desde: datetime) -> list:
    """Linhas de bronze.execucao gravadas pelo cenario A desde o inicio deste disparo."""
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT recurso, status, respostas_novas
                     FROM bronze.execucao
                    WHERE origem_carga = 'python' AND iniciado_em >= %s
                    ORDER BY execucao_id""",
                (desde,),
            )
            return [{"recurso": r, "status": s, "respostas_novas": n} for r, s, n in cur.fetchall()]
    finally:
        conn.close()


def rodada_do_banco_com(origem: str) -> str | None:
    """Devolve o identificador de uma trava vigente pertencente a uma origem."""
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT rodada_id::text FROM bronze.trava_carga
                    WHERE trava_id = 1 AND em_uso_por = %s
                      AND desde >= now() - interval '2 hours'""",
                (origem,),
            )
            linha = cur.fetchone()
            return linha[0] if linha else None
    finally:
        conn.close()


def iniciar_heartbeat(rodada_id: str, origem: str):
    """Renova a trava em uma conexao curta, sem compartilhar conexao entre threads."""
    parar = threading.Event()
    estado = {"vigente": True}

    def acompanhar():
        while not parar.wait(TRAVA_HEARTBEAT_SEGUNDOS):
            conn = None
            try:
                conn = conectar()
                if not renovar_trava(conn, rodada_id, origem):
                    estado["vigente"] = False
                    registrar(f"trava da rodada {rodada_id} perdida")
                    return
            except Exception as erro:
                registrar(f"falha ao renovar trava {rodada_id}: {type(erro).__name__}")
            finally:
                if conn is not None:
                    conn.close()

    thread = threading.Thread(target=acompanhar, name=f"heartbeat-{origem}", daemon=True)
    thread.start()
    return parar, thread, estado


def job_cenario_a(log, cmd_carga: list | None = None) -> tuple[int, dict]:
    """Carga incremental + transformacao, com a trava do banco e heartbeat; cmd_carga troca a fonte (job diario)."""
    inicio = datetime.now().astimezone()
    conn = conectar()
    rodada_id = str(uuid.uuid4())
    if not pegar_trava(conn, rodada_id):
        conn.close()
        return 409, {"status": "ignorada_trava",
                     "motivo": "outra carga esta com a trava do banco"}

    parar, thread, estado = iniciar_heartbeat(rodada_id, "python")
    try:
        env_trava = {
            "RADAR_TRAVA_EXTERNA": "1",
            "RADAR_TRAVA_RODADA_ID": rodada_id,
        }
        etapas = [rodar_etapa(cmd_carga or CMD_CARGA, log, env_trava)]
        bronze = resumo_bronze(inicio)
        corpo = {"bronze": bronze}
        if etapas[0]["codigo_saida"] != 0:
            return 500, {**corpo, "status": "erro", "etapas": etapas,
                         "motivo": "carga incremental falhou"}
        corpo["resultado_carga"] = (
            "sem_novidade"
            if bronze and all(b["status"] == "sem_novidade" for b in bronze)
            else "com_novidade"
        )
        if not estado["vigente"]:
            return 409, {**corpo, "status": "trava_perdida", "etapas": etapas,
                         "motivo": "a trava expirou ou foi assumida por outra rodada"}

        etapas.append(rodar_etapa(CMD_TRANSFORMAR, log))
        if etapas[1]["codigo_saida"] != 0:
            return 500, {**corpo, "status": "erro", "etapas": etapas,
                         "motivo": "transformacao falhou"}
        return 200, {**corpo, "status": "sucesso", "etapas": etapas}
    finally:
        parar.set()
        thread.join(timeout=2)
        soltar_trava(conn, rodada_id)
        conn.close()


def job_transformar(log) -> tuple[int, dict]:
    rodada_id = rodada_do_banco_com(ORIGEM_CENARIO_B)
    if not rodada_id:
        return 409, {"status": "sem_trava",
                     "motivo": "o cenario B precisa pegar a trava do banco antes de chamar a transformacao"}
    parar, thread, estado = iniciar_heartbeat(rodada_id, ORIGEM_CENARIO_B)
    try:
        etapa = rodar_etapa(CMD_TRANSFORMAR, log)
        if not estado["vigente"]:
            return 409, {"status": "trava_perdida", "etapas": [etapa],
                         "motivo": "a trava do cenario B expirou ou foi assumida por outra rodada"}
        if etapa["codigo_saida"] != 0:
            return 500, {"status": "erro", "etapas": [etapa], "motivo": "transformacao falhou"}
        return 200, {"status": "sucesso", "etapas": [etapa]}
    finally:
        parar.set()
        thread.join(timeout=2)


JOBS = {"/rodar/cenario-a": ("cenario-a", job_cenario_a),
        "/rodar/cenario-a-diario": ("cenario-a-diario", lambda log: job_cenario_a(log, CMD_CARGA_DIARIA)),
        "/rodar/transformar": ("transformar", job_transformar)}
# Jobs longos demais para uma resposta HTTP sincrona: aceitos com 202 + job_id,
# rodam em thread e o n8n consulta GET /job/<id> ate 'concluido' (spec 8.1).
JOBS_ASSINCRONOS = {"/rodar/cenario-a"}
REGISTRO_LOCK = threading.Lock()
REGISTRO_JOBS: dict[str, dict] = {}    # job_id -> estado e resultado (em memoria)


def disparar_assincrono(nome: str, funcao) -> tuple[int, dict]:
    """Aceita o job com 202 + job_id e o roda em thread; resultado fica no registro."""
    if TRAVA_LOCAL.locked():
        return 409, {"job": nome, "status": "ocupado", "motivo": "ja existe um job rodando neste container"}
    job_id = str(uuid.uuid4())
    with REGISTRO_LOCK:
        REGISTRO_JOBS[job_id] = {"job_id": job_id, "job": nome, "estado": "em_andamento",
                                 "iniciado_em": agora(), "resultado": None}
        for velho in list(REGISTRO_JOBS)[:-MAX_JOBS_REGISTRO]:  # dict mantem a ordem de insercao
            REGISTRO_JOBS.pop(velho, None)

    def rodar():
        try:
            codigo, corpo = executar_job(nome, funcao)
        except Exception as erro:  # executar_job ja trata; cinto e suspensorio para o registro nao travar
            codigo, corpo = 500, {"status": "erro", "motivo": f"erro no disparador: {type(erro).__name__}"}
        with REGISTRO_LOCK:
            if job_id in REGISTRO_JOBS:  # pode ter saido da janela dos MAX_JOBS_REGISTRO
                REGISTRO_JOBS[job_id].update(estado="concluido", fim_em=agora(),
                                             resultado={"codigo_http": codigo, "corpo": corpo})

    threading.Thread(target=rodar, name=f"job-{nome}", daemon=True).start()
    return 202, {"job": nome, "job_id": job_id, "status": "aceito", "consulta": f"/job/{job_id}"}


def limpar_logs_antigos() -> None:
    arquivos = sorted(Path(DIR_LOGS).glob("*.log"))
    for velho in arquivos[:-MAX_LOGS]:
        velho.unlink(missing_ok=True)


def executar_job(nome: str, funcao) -> tuple[int, dict]:
    if not TRAVA_LOCAL.acquire(blocking=False):
        return 409, {"job": nome, "status": "ocupado", "motivo": "ja existe um job rodando neste container"}
    inicio = time.monotonic()
    caminho_log = Path(DIR_LOGS, f"{datetime.now():%Y%m%d-%H%M%S}-{nome}.log")
    try:
        registrar(f"job {nome} iniciado (log {caminho_log.name})")
        with open(caminho_log, "w", encoding="utf-8") as log:
            try:
                codigo_http, corpo = funcao(log)
            except Exception as erro:  # erro do proprio disparador (ex.: banco fora)
                log.write(f"\nERRO DO DISPARADOR: {erro!r}\n")
                codigo_http, corpo = 500, {"status": "erro", "motivo": f"erro no disparador: {type(erro).__name__}"}
        saida = "".join(e.pop("_saida", "") for e in corpo.get("etapas", []))
        corpo = {"job": nome, **corpo, "duracao_s": round(time.monotonic() - inicio, 1),
                 "commit": commit_do_codigo(), "log": caminho_log.name,
                 "saida_final": saida.strip().splitlines()[-LINHAS_SAIDA_RESPOSTA:]}
        registrar(f"job {nome} terminou: {corpo['status']} (HTTP {codigo_http}, {corpo['duracao_s']} s)")
        limpar_logs_antigos()
        return codigo_http, corpo
    finally:
        TRAVA_LOCAL.release()


def permitir_post(ip: str) -> bool:
    """Limita disparos por IP sem confiar em cabecalho encaminhado."""
    agora_mono = time.monotonic()
    limite = agora_mono - RATE_JANELA_SEGUNDOS
    with RATE_LOCK:
        tentativas = [t for t in POSTS_POR_IP.get(ip, []) if t > limite]
        if len(tentativas) >= RATE_LIMITE_POST:
            POSTS_POR_IP[ip] = tentativas
            return False
        tentativas.append(agora_mono)
        POSTS_POR_IP[ip] = tentativas
        if len(POSTS_POR_IP) > 1024:
            POSTS_POR_IP.clear()
        return True


class Disparador(BaseHTTPRequestHandler):
    server_version = "radar-etl"
    sys_version = ""

    def responder(self, codigo: int, corpo: dict, cabecalhos: dict | None = None) -> None:
        dados = json.dumps(corpo, ensure_ascii=False, indent=1).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for nome, valor in (cabecalhos or {}).items():
            self.send_header(nome, valor)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _token_valido(self) -> bool:
        enviado = self.headers.get("X-Radar-Token", "")
        return bool(TOKEN) and hmac.compare_digest(enviado.encode(), TOKEN.encode())

    def do_GET(self):
        if self.path == "/saude":
            self.responder(200, {"status": "ocupado" if TRAVA_LOCAL.locked() else "livre",
                                 "commit": commit_do_codigo()})
        elif self.path.startswith("/job/"):
            if not self._token_valido():
                self.responder(401, {"status": "nao_autorizado"})
                return
            with REGISTRO_LOCK:
                registro = REGISTRO_JOBS.get(self.path[len("/job/"):])
                corpo = dict(registro) if registro else None  # copia sob o lock
            if corpo is None:
                self.responder(404, {"status": "nao_encontrado",
                                     "motivo": "job desconhecido ou fora da janela do registro"})
            else:
                self.responder(200, corpo)
        else:
            self.responder(404, {"status": "nao_encontrado"})

    def do_POST(self):
        if self.path not in JOBS:
            self.responder(404, {"status": "nao_encontrado"})
            return
        if not permitir_post(self.client_address[0]):
            self.responder(429, {"status": "limite", "motivo": "muitos disparos recentes"},
                           {"Retry-After": str(RATE_JANELA_SEGUNDOS)})
            return
        if not self._token_valido():
            self.responder(401, {"status": "nao_autorizado"})
            return
        nome, funcao = JOBS[self.path]
        if self.path in JOBS_ASSINCRONOS:
            self.responder(*disparar_assincrono(nome, funcao))
        else:
            self.responder(*executar_job(nome, funcao))

    def log_message(self, formato, *args):  # access log curto, sem cabecalhos
        if self.path == "/saude" and self.client_address[0] == "127.0.0.1":
            return  # healthcheck do proprio container: nao polui o log
        registrar(f"{self.address_string()} {formato % args}")


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("RADAR_ETL_TOKEN ausente: defina no .env.")
    Path(DIR_LOGS).mkdir(parents=True, exist_ok=True)
    registrar(f"disparador ouvindo na porta {PORTA} (commit {commit_do_codigo()})")
    ThreadingHTTPServer(("0.0.0.0", PORTA), Disparador).serve_forever()
