# app.py
import os
import json
import logging
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# Config via environment variables
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")            # Bearer token (ACCESS TOKEN)
WHATSAPP_PHONE_ID = os.getenv("WHATSAPP_PHONE_ID")      # Phone number id (from Meta)
RECIPIENT_PHONE = os.getenv("RECIPIENT_PHONE", "5544991561510")  # seu número em formato internacional sem +
API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v17.0")

if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_ID:
    app.logger.warning("WHATSAPP_TOKEN e/ou WHATSAPP_PHONE_ID não configurados. A API WhatsApp não funcionará até que sejam setados.")

WHATSAPP_API_URL = f"https://graph.facebook.com/{API_VERSION}/{WHATSAPP_PHONE_ID}/messages"

def build_message_payload(form_data: dict) -> dict:
    """Cria payload compatível com WhatsApp Cloud API (text message)."""
    # monta uma mensagem formatada
    lines = [
        "📩 *Novo Pedido de Orçamento*",
        "",
        f"*Nome:* {form_data.get('nome','-')}",
        f"*E-mail:* {form_data.get('email','-')}",
        f"*Telefone:* {form_data.get('telefone','-')}",
        f"*Estado:* {form_data.get('estado','-')}",
        f"*Cidade:* {form_data.get('cidade','-')}",
        "",
        "*Natureza da operação:*",
        f"{form_data.get('natureza','-')}",
        "",
        "*Serviços solicitados:*",
    ]
    servicos = form_data.get("servicos", [])
    if isinstance(servicos, list) and servicos:
        for s in servicos:
            lines.append(f"- {s}")
    else:
        lines.append("- Nenhum especificado")

    lines.append("")
    lines.append("Enviado via site — Total Security")
    text = "\n".join(lines)

    payload = {
        "messaging_product": "whatsapp",
        "to": RECIPIENT_PHONE,
        "type": "text",
        "text": {"body": text}
    }
    return payload

@app.route("/submit-orcamento", methods=["POST"])
def submit_orcamento():
    data = request.get_json() or {}
    app.logger.info("Recebido form: %s", data)

    # Validações mínimas
    if not data.get("nome") and not data.get("telefone"):
        return jsonify({"ok": False, "error": "Informe pelo menos nome ou telefone."}), 400

    payload = build_message_payload(data)

    # Se não há token, grava como fallback e informa
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_ID:
        # fallback: salvar em arquivo
        filename = "orcamentos_fallback.jsonl"
        with open(filename, "a", encoding="utf-8") as f:
            f.write(json.dumps({"payload": payload, "raw": data}, ensure_ascii=False) + "\n")
        return jsonify({"ok": True, "warning": "WHATSAPP não configurado. Pedido salvo localmente."})

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }

    try:
        resp = requests.post(WHATSAPP_API_URL, headers=headers, json=payload, timeout=10)
    except Exception as e:
        app.logger.exception("Erro ao conectar WhatsApp API")
        # fallback: salvar localmente
        with open("orcamentos_fallback.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"error": str(e), "raw": data}, ensure_ascii=False) + "\n")
        return jsonify({"ok": False, "error": "Erro de conexão com API. Pedido salvo localmente."}), 500

    if resp.status_code in (200, 201):
        return jsonify({"ok": True, "meta": resp.json()})
    else:
        app.logger.error("WhatsApp API retornou %s: %s", resp.status_code, resp.text)
        # salva fallback
        with open("orcamentos_fallback.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"status_code": resp.status_code, "resp_text": resp.text, "raw": data}, ensure_ascii=False) + "\n")
        return jsonify({"ok": False, "error": "WhatsApp API retornou erro. Pedido salvo localmente.", "details": resp.text}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
