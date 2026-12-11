#!/usr/bin/env python3
"""Pilote une session pi longue en mode RPC (JSONL stdin/stdout) via kapitsa.

usage: pi-rpc.py --worktree W --tache T --num NNN [--session ID] [--no-bash]
                 [--thinking off|low|high|xhigh] [--timeout S] [--port P]

Envoie le brief NNN à pi, journalise les frames dans NNN-run.log, répond
`cancelled` aux dialogues (pi 1.8 n'a pas de garde-fou : on bloque tout dialogue),
attend `agent_settled`, puis vérifie le marqueur PI-REPLY-END de NNN-reply.md.
Si la réponse manque mais que pi a produit un texte final, l'écrit en secours
(et le signale FALLBACK).

Codes : 0 READY, 1 autre résultat, 2 lancement refusé.
"""
import argparse, json, os, select, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
MARKER = "PI-REPLY-END"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worktree", required=True)
    ap.add_argument("--tache", required=True)
    ap.add_argument("--num", required=True)
    ap.add_argument("--session", default=None)
    ap.add_argument("--no-bash", action="store_true")
    ap.add_argument("--thinking", default=os.environ.get("PI_LOCAL_THINKING", "off"))
    ap.add_argument("--timeout", type=int, default=int(os.environ.get("PI_LOCAL_TIMEOUT", "3600")))
    ap.add_argument("--port", default=os.environ.get("PI_LOCAL_PORT", "8001"))
    a = ap.parse_args()

    if a.thinking not in ("off", "low", "high", "xhigh"):
        print("pi-rpc: thinking doit être off|low|high|xhigh (ce modèle refuse medium)", file=sys.stderr)
        return 2
    if not (a.num.isdigit() and len(a.num) == 3):
        print("pi-rpc: --num sur trois chiffres", file=sys.stderr)
        return 2

    wt = os.path.abspath(a.worktree)
    exchange = os.path.join(wt, ".pi-exchange", a.tache)
    brief = os.path.join(exchange, f"{a.num}-brief.md")
    reply = os.path.join(exchange, f"{a.num}-reply.md")
    runlog = os.path.join(exchange, f"{a.num}-run.log")
    os.makedirs(exchange, exist_ok=True)
    if not os.path.isfile(brief):
        print(f"pi-rpc: brief introuvable : {brief}", file=sys.stderr)
        return 2
    if os.path.exists(reply):
        print(f"pi-rpc: réponse déjà présente, prends le numéro suivant : {reply}", file=sys.stderr)
        return 2
    session = a.session or f"pi-{a.tache}-{a.num}"

    # Serveur kapitsa persistant.
    r = subprocess.run(["bash", os.path.join(SKILL, "scripts", "ensure-server.sh")],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("pi-rpc: serveur kapitsa indisponible :", r.stdout.strip(), r.stderr.strip(), file=sys.stderr)
        return 2

    # Contexte servi (champ context_fit de /v1/models), pour KAPITSA_PI_CONTEXT.
    import urllib.request
    model = os.environ.get("PI_LOCAL_MODEL", "nace-ai/Qwen4-35B-A3B-MLX-4bit")
    context = "861960"
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=5) as resp:
            for m in json.load(resp).get("data", []):
                if m.get("active"):
                    model = m.get("id", model)
                    context = str(m.get("context_fit") or m.get("context_length") or context)
                    break
    except Exception:
        pass

    # Lancement direct de pi (pas le wrapper `kapitsa pi`) : flux RPC propre sur
    # stdout et arrêt propre par fermeture de stdin. Le wrapper ne propage pas
    # EOF et polluerait stdout.
    cmd = ["pi", "-e", os.path.join(HERE, "pi-kapitsa-provider.js"),
           "--provider", "kapitsa", "--model", model,
           "--thinking", a.thinking, "--session-id", session, "--mode", "rpc"]
    if a.no_bash:
        cmd += ["--exclude-tools", "bash"]

    env = dict(os.environ)
    env["KAPITSA_NO_AUTO_UPDATE"] = "1"  # sinon blocage ~300 s (check de mise à jour)
    env["KAPITSA_PI_BASE_URL"] = f"http://127.0.0.1:{a.port}"  # racine, pas /v1
    env["KAPITSA_PI_MODEL"] = model
    env["KAPITSA_PI_CONTEXT"] = context
    env["KAPITSA_API_KEY"] = "local"  # clé factice : pi exige une clé, le serveur n'en vérifie aucune

    log = open(runlog, "w", encoding="utf-8")
    proc = subprocess.Popen(cmd, cwd=wt, env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, start_new_session=True)

    def send(frame: dict) -> None:
        proc.stdin.write(json.dumps(frame).encode("utf-8") + b"\n")
        proc.stdin.flush()

    def logline(s: str) -> None:
        log.write(s + "\n")
        log.flush()

    prompt = (f"Lis .pi-exchange/{a.tache}/{a.num}-brief.md et suis-le à la lettre.")
    # pi 1.8.0 n'envoie pas de frame `ready` en premier : on envoie tout de suite.
    send({"id": "p1", "type": "prompt", "message": prompt})
    logline(f">>> prompt: {prompt}")

    fd = proc.stdout.fileno()
    buf = b""
    deadline = time.time() + a.timeout
    deltas: list[str] = []
    last_assistant = ""
    settled = False
    prompt_ok = None

    while time.time() < deadline and not settled:
        r, _, _ = select.select([fd], [], [], 2)
        if not r:
            if proc.poll() is not None:
                break
            continue
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf and not settled:
            line, buf = buf.split(b"\n", 1)
            line = line.strip(b"\r").strip()
            if not line:
                continue
            try:
                f = json.loads(line.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                logline("RAW: " + line.decode("utf-8", "replace")[:500])
                continue
            t = f.get("type")
            if t == "response" and f.get("id") == "p1":
                prompt_ok = bool(f.get("success"))
                logline(f"<<< response prompt success={prompt_ok} data={f.get('data')}")
                if not prompt_ok:
                    logline(f"ERREUR: {f.get('error')}")
            elif t == "extension_ui_request":
                # pi 1.8 n'a pas de garde-fou : on bloque tous les dialogues et on les journalise.
                logline("DIALOGUE bloqué: " + json.dumps(f, ensure_ascii=False)[:400])
                send({"type": "extension_ui_response", "id": f.get("id"), "cancelled": True})
            elif t == "message_update":
                ev = f.get("assistantMessageEvent", {})
                if ev.get("type") == "text_delta":
                    deltas.append(ev.get("delta", ""))
                elif ev.get("type") == "tool_execution_start":
                    logline(f"outil: {ev.get('toolName')} {json.dumps(ev.get('args'), ensure_ascii=False)[:300]}")
            elif t == "message_end" and f.get("message", {}).get("role") == "assistant":
                content = f["message"].get("content", [])
                parts = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"]
                if parts:
                    last_assistant = "\n".join(parts)
            elif t == "agent_settled":
                settled = True
                logline("<<< agent_settled")
            elif t == "notice":
                logline("notice: " + json.dumps(f, ensure_ascii=False)[:300])

    if not settled:
        logline("TIMEOUT ou processus terminé avant agent_settled")
        try:
            send({"id": "ab", "type": "abort"})
        except Exception:
            pass

    # Arrêt propre : fermeture de stdin (pi s'arrête de lui-même), sinon SIGTERM
    # du groupe (pi 1.8 gère SIGTERM comme un arrêt ordonné), puis SIGKILL.
    import signal
    try:
        proc.stdin.close()
    except BrokenPipeError:
        pass
    try:
        rc = proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            rc = proc.wait(timeout=10)
        except (subprocess.TimeoutExpired, ProcessLookupError):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            rc = proc.wait()
    logline(f"<<< exit code {rc}")
    log.close()

    final_text = last_assistant or "".join(deltas)
    state = "ABSENT"
    if os.path.isfile(reply):
        with open(reply, encoding="utf-8") as fh:
            lines = [l.rstrip("\r\n") for l in fh if l.strip()]
        if lines and lines[-1].strip() == MARKER:
            state = "READY"
        else:
            state = "INCOMPLET"
    fallback = ""
    if state != "READY" and final_text:
        with open(reply, "w", encoding="utf-8") as fh:
            fh.write(final_text.rstrip() + "\n\n" + MARKER + "\n")
        state = "READY"
        fallback = "FALLBACK(reply écrite depuis le texte final) "

    mode = "protege" if a.no_bash else "auto"
    print(f"MODE: {mode}")
    print(f"ETAT: {state} {fallback}settled={settled} prompt_ok={prompt_ok}")
    print(f"SESSION: {session}")
    print(f"REPONSE: {reply}")
    print(f"JOURNAL: {runlog}")
    return 0 if state == "READY" else 1


if __name__ == "__main__":
    sys.exit(main())
