# SPDX-License-Identifier: Apache-2.0
"""Log di tracciabilita' per ogni esecuzione degli script del repo.

Uso:
    from runlog import RunLog
    with RunLog("nome_script", params=vars(args), inputs=[...]) as log:
        ...
        log.info("messaggio")
        log.output("percorso/file_prodotto")      # registra sha256 e dimensione
Scrive in logs/: <data>_<script>.log (testo) e <data>_<script>.json (riassunto strutturato) con
riga di comando, parametri, versioni (python, sumo, netconvert, osmium), commit git, host, checksum di
input e output, durata ed esito (anche in caso di errore, con traceback)."""
import hashlib, json, logging, os, platform, shutil, socket, subprocess, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path


def sha256(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk): h.update(b)
    return h.hexdigest()


def _cmd(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if out.returncode != 0: return None
        lines = (out.stdout or out.stderr).strip().splitlines()
        return lines[0] if lines else ""
    except Exception:
        return None


def _file_info(p):
    p = Path(p)
    return {"path": str(p), "bytes": p.stat().st_size, "sha256": sha256(p)} if p.is_file() else {"path": str(p), "missing": True}


class RunLog:
    def __init__(self, script, params=None, inputs=(), logdir="logs"):
        self.script, self.params, self.inputs, self.logdir = script, params or {}, list(inputs), Path(logdir)
        self.outputs, self.status, self.t0 = [], "running", time.time()

    def __enter__(self):
        self.logdir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        base, n = f"{stamp}_{self.script}", 1
        while (self.logdir / f"{base}.json").exists() or (self.logdir / f"{base}.log").exists():   # mai sovrascrivere un log esistente
            n += 1; base = f"{stamp}_{self.script}_{n}"
        self.base = self.logdir / base
        self.logger = logging.getLogger(f"runlog.{self.script}.{stamp}"); self.logger.setLevel(logging.INFO); self.logger.handlers.clear()
        fmt = logging.Formatter("%(asctime)sZ  %(levelname)s  %(message)s", "%Y-%m-%dT%H:%M:%S")
        for h in (logging.FileHandler(f"{self.base}.log", encoding="utf-8"), logging.StreamHandler(sys.stderr)):
            h.setFormatter(fmt); self.logger.addHandler(h)
        git = _cmd(["git", "rev-parse", "--short", "HEAD"]); dirty = bool(_cmd(["git", "status", "--porcelain"])) if git else None
        self.meta = {"script": self.script, "started_utc": stamp, "argv": sys.argv, "cwd": os.getcwd(), "host": socket.gethostname(),
                     "python": platform.python_version(), "platform": platform.platform(),
                     "git_commit": git, "git_dirty": dirty, "params": self.params,
                     "versions": {t: _cmd([t, "--version"]) for t in ("sumo", "netconvert", "duarouter", "osmium") if shutil.which(t)}}
        self.logger.info("INIZIO %s | commit=%s%s | argv=%s", self.script, git or "n/d (non e' un repo git)", " (modifiche non committate)" if dirty else "", sys.argv)
        self.logger.info("parametri: %s", json.dumps(self.params, default=str, ensure_ascii=False))
        self.meta["inputs"] = [_file_info(p) for p in self.inputs]
        for i in self.meta["inputs"]: self.logger.info("input: %s", i)
        return self

    def info(self, msg, *a): self.logger.info(msg, *a)
    def warn(self, msg, *a): self.logger.warning(msg, *a)

    def output(self, path):
        info = _file_info(path); self.outputs.append(info); self.logger.info("output: %s", info)

    def __exit__(self, et, ev, tb):
        if et is None or (et is SystemExit and not ev.code): self.status = "ok"
        elif et is SystemExit:                                  # uscita volontaria con codice != 0 (es. controllo di qualita' fallito)
            self.status = f"interrotto (exit {ev.code})"; self.logger.error("INTERROTTO con codice %s", ev.code)
        else:
            self.status = "errore"; self.logger.error("ERRORE: %s", "".join(traceback.format_exception(et, ev, tb)))
        self.meta.update(outputs=self.outputs, status=self.status, duration_s=round(time.time() - self.t0, 1))
        self.logger.info("FINE %s in %.1f s", self.status, self.meta["duration_s"])
        Path(f"{self.base}.json").write_text(json.dumps(self.meta, indent=2, default=str, ensure_ascii=False), encoding="utf-8")
        return False
