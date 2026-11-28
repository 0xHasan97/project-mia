"""Chat to PDF. Needs: pip install fpdf2"""

from datetime import datetime


def export_conversation_pdf(conversation: dict) -> bytes:
    try:
        from fpdf import FPDF
    except ImportError:
        raise RuntimeError("Install: pip install fpdf2")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    pdf.multi_cell(0, 10, conversation.get("title", "Chat"))
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 5,
             f"Exported: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
             ln=True)
    created = conversation.get("created", "")
    if created:
        pdf.cell(0, 5,
                 f"Created: {created[:19].replace('T', ' ')}",
                 ln=True)
    pdf.ln(4)

    for m in conversation.get("messages", []):
        role = m.get("role", "user")
        text = m.get("text", "")

        pdf.set_font("Helvetica", "B", 11)
        if role == "user":
            pdf.set_text_color(40, 90, 200)
            label = "You"
        elif role == "think":
            pdf.set_text_color(140, 140, 160)
            label = "Thinking"
        else:
            pdf.set_text_color(40, 130, 60)
            label = "Mia"

        pdf.cell(0, 7, label, ln=True)

        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(20, 20, 20)
        safe = text.encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 5, safe)
        pdf.ln(3)

    out = pdf.output(dest="S")
    if isinstance(out, str):
        return out.encode("latin-1")
    return bytes(out)
