"""Servidor HTTP nativo em Python servindo a API JSON do Truco Paulista e o frontend web."""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from truco.engine import RankingStore
from truco.web.session import WebGameSession

STATIC_DIR = Path(__file__).resolve().parent / "static"


class TrucoHTTPServer(ThreadingHTTPServer):
    """Servidor HTTP com uma instância de WebGameSession compartilhada."""

    # No Windows, SO_REUSEADDR permite dividir a mesma porta com outro processo já em execução.
    allow_reuse_address = sys.platform != "win32"

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        seed: int | None = None,
        ranking_store: RankingStore | None = None,
    ) -> None:
        self.session = WebGameSession(seed=seed, ranking_store=ranking_store)
        super().__init__(server_address, TrucoRequestHandler)


class TrucoRequestHandler(BaseHTTPRequestHandler):
    """Manipulador de rotas REST e arquivos estáticos do frontend web."""

    server: TrucoHTTPServer

    def log_message(self, format: str, *args: Any) -> None:
        # Mantém o terminal limpo exibindo apenas inicialização/erros relevantes
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/state":
            self._send_json(self.server.session.get_snapshot())
            return

        if path in ("/", "/index.html"):
            self._serve_static("index.html")
            return

        if path.startswith("/static/"):
            rel = path.removeprefix("/static/")
            self._serve_static(rel)
            return

        self._send_json({"error": f"Rota não encontrada: {path}"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json_body()

        try:
            if path == "/api/play":
                card_index = int(body["card_index"])
                covered = bool(body.get("covered", False))
                payload = self.server.session.play_human_card(card_index, covered=covered)
            elif path == "/api/truco":
                payload = self.server.session.call_human_truco()
            elif path == "/api/accept":
                payload = self.server.session.accept_human_truco()
            elif path == "/api/fold":
                payload = self.server.session.fold_human_truco()
            elif path == "/api/signal":
                signal_code = str(body["signal"])
                payload = self.server.session.send_human_signal(signal_code)
            elif path == "/api/directive":
                directive_code = str(body["directive"])
                payload = self.server.session.send_human_directive(directive_code)
            elif path == "/api/partner-advice":
                choice = str(body["choice"])
                payload = self.server.session.respond_partner_advice(choice)
            elif path == "/api/step":
                payload = self.server.session.step_ai_or_transition()
            elif path == "/api/new-match":
                payload = self.server.session.reset_match()
            elif path == "/api/ranking/reset":
                payload = self.server.session.reset_ranking()
            elif path == "/api/debug/inspect":
                payload = self.server.session.inspect_state()
            elif path == "/api/debug/toggle-reveal":
                payload = self.server.session.toggle_reveal_cards()
            elif path == "/api/debug/clear":
                payload = self.server.session.clear_debug()
            elif path == "/api/debug/log":
                category = str(body.get("category", "UI"))
                message = str(body.get("message", ""))
                payload = self.server.session.log_ui_debug(category, message)
            else:
                self._send_json({"error": f"Rota POST inválida: {path}"}, status=HTTPStatus.NOT_FOUND)
                return

            self._send_json(payload)
        except (KeyError, ValueError, IndexError) as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json({"error": f"Erro interno: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _send_json(self, data: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        encoded = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def _serve_static(self, relative_path: str) -> None:
        target = (STATIC_DIR / relative_path).resolve()
        if not target.is_relative_to(STATIC_DIR.resolve()) or not target.is_file():
            self._send_json({"error": "Arquivo estático não encontrado."}, status=HTTPStatus.NOT_FOUND)
            return

        content = target.read_bytes()
        mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "text/javascript"):
            content_type = f"{content_type}; charset=utf-8"

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)


def run_server(host: str = "127.0.0.1", port: int = 8085, seed: int | None = None) -> None:
    """Inicia o servidor web do Truco Paulista, evitando conflito silencioso de porta."""
    server: TrucoHTTPServer | None = None
    chosen_port = port
    for candidate_port in range(port, port + 20):
        try:
            server = TrucoHTTPServer((host, candidate_port), seed=seed)
            chosen_port = candidate_port
            break
        except OSError:
            continue

    if server is None:
        raise OSError(f"Nenhuma porta livre encontrada entre {port} e {port + 19}.")

    if chosen_port != port:
        print(f"Aviso: porta {port} já estava em uso por outro serviço.")
    print(f"Truco Paulista Web rodando em http://{host}:{chosen_port}")
    print("Pressione Ctrl+C para encerrar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor...")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor Web do Truco Paulista (Python + HTML/CSS/JS)")
    parser.add_argument("--host", default="127.0.0.1", help="Endereço de escuta (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8085, help="Porta HTTP (padrão: 8085)")
    parser.add_argument("--seed", type=int, default=None, help="Seed opcional para baralho/IA determinísticos")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, seed=args.seed)


if __name__ == "__main__":
    main()
