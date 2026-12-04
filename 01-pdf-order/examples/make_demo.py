"""Generate a synthetic two-column example PDF in the current directory."""
from reportlab.pdfgen import canvas

pdf = canvas.Canvas("paired-columns.pdf", pagesize=(600, 780), invariant=1)
pdf.setFont("Helvetica-Bold", 15)
pdf.drawCentredString(300, 697, "Cross-column title")
pdf.setFont("Helvetica", 10)
for i in range(6):
    pdf.drawString(44, 650-i*20, f"Left {i+1} has six independent words here.")
    pdf.drawString(323, 650-i*20, f"Right {i+1} has six independent words here.")
pdf.showPage()
pdf.save()
