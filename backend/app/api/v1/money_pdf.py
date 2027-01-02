from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from app.branding import draw_brand, foreground
from . import bulletin  # polices Vera enregistrées au chargement


def render(bill, payment, brand):
    out = BytesIO()
    page = Canvas(out, pagesize=A4)
    title = "Reçu de paiement" if payment else "Facture"
    page.setTitle(title)

    def line(y, value, size=12, bold=False, color="#12393F"):
        font = "Vera-Bold" if bold else "Vera"
        text = " ".join(str(value).split())
        page.setFillColor(color)
        page.setFont(font, min(size, size*440/max(1,page.stringWidth(text,font,size))))
        page.drawString(46,y,text)

    def money(amount):
        return f"{int(amount):,} XOF".replace(",", " ")

    page.setFillColor(brand["color"])
    page.rect(0,700,596,143,fill=1,stroke=0)
    line(790,bill.school_name,16,True,foreground(brand["color"]))
    line(740,title,26,True,foreground(brand["color"]))
    line(658,"Facture   /   "+bill.invoice_number,11,True)
    line(635,f"Émission   {bill.issued_at}     •     Année scolaire   {bill.year}")
    line(580,f"{bill.first_name} {bill.last_name}",18,True)
    line(555,"Matricule   "+bill.matricule)
    line(491,bill.label,15,True)
    line(462,f"Facturé   {money(bill.total_amount)}")
    if bill.due_date:
        line(437,f"Échéance   {bill.due_date}")
    if payment:
        line(385,"Reçu   /   "+payment["number"],11,True)
        line(360,"Paiement du "+payment["date"][:10]+"   •   Niamey")
    page.setFillColor("#E4F5EE")
    page.rect(32,255,530,69,stroke=0,fill=1)
    line(282,("Montant reçu     "+money(payment["amount"]) if payment else
              "Solde à l’édition     "+money(bill.balance)),19,True)
    line(63,"Document confidentiel",10)
    draw_brand(page, 440, 56, brand, 700)
    page.save()
    return out.getvalue()
