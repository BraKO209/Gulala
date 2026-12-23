import base64
import html
import os

from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtGui import QTextDocument, QPageLayout
from PyQt6.QtCore import QDateTime, QByteArray, QMarginsF

from database.connection import get_connection
from config import (
    PDF_BACKUP_DIR, LOGO_PATH, APP_NAME, APP_SLOGAN,
    COLOR_ORANGE, COLOR_YELLOW, COLOR_CREAM, COLOR_CREAM_LIGHT,
    COLOR_BORDER, COLOR_BROWN, COLOR_BROWN_MUTED,
    format_money,
)


def cargar_logo_base64(logo_bytes_hex=None):
    """
    Devuelve el logo en base64 (MIME png) priorizando resources/logo_gulala.png
    y usando logo_bytes de la BD como respaldo.
    """
    if os.path.exists(LOGO_PATH):
        try:
            with open(LOGO_PATH, "rb") as f:
                data = f.read()
            if data:
                return base64.b64encode(data).decode("ascii")
        except Exception:
            pass
    if logo_bytes_hex:
        try:
            return QByteArray.fromHex(logo_bytes_hex.encode()).toBase64().data().decode("ascii")
        except Exception:
            pass
    return ""


def construir_html_ticket_cliente(
    pedido,
    order_number,
    nombre_local=APP_NAME,
    texto_header="GULALA - Burritos y Combos",
    texto_pie="¡Gracias por tu compra!",
    logo_b64="",
    fecha_hora=None,
    logo_width=88,
):
    """
    Genera el HTML estilizado del Ticket de Cliente con la paleta oficial GULALA
    (Orange #EC6426, Yellow #F8A91F, Cream #FDE3CF, Brown #632713) y el logo centrado.
    Compatible con QTextDocument (impresión / PDF) y QTextBrowser (vista previa).
    """
    fecha_txt = fecha_hora or QDateTime.currentDateTime().toString("dd/MM/yyyy hh:mm")
    esc = lambda s: html.escape(str(s or ""))

    logo_block = ""
    if logo_b64:
        logo_block = (
            f"<div style='text-align:center; margin-bottom:6px;'>"
            f"<img src='data:image/png;base64,{logo_b64}' width='{logo_width}' />"
            f"</div>"
        )

    delivery_meta = ""
    if (pedido.get("km_delivery") or 0) > 0:
        delivery_meta = (
            f"<tr>"
            f"<td style='color:{COLOR_BROWN_MUTED}; font-size:10px;'><b>Delivery:</b></td>"
            f"<td style='text-align:right; color:{COLOR_BROWN}; font-size:10px;'>{pedido['km_delivery']:g} km</td>"
            f"</tr>"
        )

    item_rows = []
    for it in pedido.get("items", []):
        nombre = it.get("nombre", "")
        if it.get("opcion_proteina"):
            nombre += f" ({it['opcion_proteina']})"
        qty = it.get("qty", 1)
        line_total = format_money(it.get("line_total", 0))

        item_rows.append(
            f"<tr>"
            f"<td style='padding:5px 2px 2px 0; color:{COLOR_BROWN}; font-size:11px; font-weight:bold; border-top:1px solid {COLOR_CREAM};'>{esc(nombre)}</td>"
            f"<td style='padding:5px 4px 2px 4px; text-align:center; color:{COLOR_BROWN}; font-size:11px; border-top:1px solid {COLOR_CREAM};'>x{qty}</td>"
            f"<td style='padding:5px 0 2px 4px; text-align:right; color:{COLOR_BROWN}; font-size:11px; font-weight:bold; border-top:1px solid {COLOR_CREAM};'>{line_total}</td>"
            f"</tr>"
        )

        detalles = []
        if it.get("excluded_ingredient_names"):
            detalles.append(f"Sin: {', '.join(it['excluded_ingredient_names'])}")
        if it.get("added_ingredient_names"):
            detalles.append(f"+ {', '.join(it['added_ingredient_names'])}")
        if it.get("side_nombre"):
            detalles.append(f"Acomp.: {it['side_nombre']}")
        if it.get("drink_nombre"):
            detalles.append(f"Bebida: {it['drink_nombre']}")
        for ex in it.get("extras", []):
            detalles.append(f"Extra: {ex['nombre']}")
        if it.get("nota_cocina"):
            detalles.append(f"Nota: {it['nota_cocina']}")

        for det in detalles:
            item_rows.append(
                f"<tr>"
                f"<td colspan='3' style='padding:0 0 2px 10px; font-size:9.5px; color:{COLOR_BROWN_MUTED};'>• {esc(det)}</td>"
                f"</tr>"
            )

    delivery_total_row = ""
    if (pedido.get("costo_delivery") or 0) > 0:
        delivery_total_row = (
            f"<tr>"
            f"<td style='font-size:10.5px; color:{COLOR_BROWN}; padding:2px 0;'>Delivery</td>"
            f"<td style='text-align:right; font-size:10.5px; color:{COLOR_BROWN}; font-weight:bold; padding:2px 0;'>{format_money(pedido['costo_delivery'])}</td>"
            f"</tr>"
        )

    num_fmt = f"#{int(order_number):04d}" if str(order_number).isdigit() else f"#{esc(order_number)}"

    header_html = esc(texto_header).replace("\n", "<br>")
    pie_html = esc(texto_pie).replace("\n", "<br>")

    return f"""
<html>
<body style="font-family: 'Segoe UI', Arial, sans-serif; color:{COLOR_BROWN}; margin:0; padding:6px;">
  <table width="100%" cellspacing="0" cellpadding="0"
         style="border:1.5px solid {COLOR_BORDER}; background:#FFFFFF;">
    <!-- Franja superior de marca -->
    <tr>
      <td style="background:{COLOR_ORANGE}; height:6px; font-size:1px;">&nbsp;</td>
    </tr>
    <tr>
      <td style="padding:12px 12px 8px 12px; text-align:center;">
        {logo_block}
        <div style="font-size:18px; font-weight:900; color:{COLOR_BROWN}; letter-spacing:2px;">
          {esc(nombre_local.upper())}
        </div>
        <div style="font-size:9px; font-weight:bold; color:{COLOR_ORANGE}; letter-spacing:1.2px; margin-top:2px;">
          {esc(APP_SLOGAN.upper())}
        </div>
        <div style="font-size:10px; color:{COLOR_BROWN_MUTED}; margin-top:4px;">
          {header_html}
        </div>
      </td>
    </tr>

    <!-- Cintillo Ticket de Cliente -->
    <tr>
      <td style="background:{COLOR_CREAM}; padding:5px 12px; text-align:center;
                 border-top:1px solid {COLOR_BORDER}; border-bottom:1px solid {COLOR_BORDER};">
        <span style="font-size:10px; font-weight:900; color:{COLOR_BROWN}; letter-spacing:1.4px;">
          TICKET DE CLIENTE &nbsp;•&nbsp; {num_fmt}
        </span>
      </td>
    </tr>

    <!-- Metadatos -->
    <tr>
      <td style="padding:8px 12px 4px 12px;">
        <table width="100%" cellspacing="0" cellpadding="2">
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:10px;"><b>Fecha:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:10px;">{esc(fecha_txt)}</td>
          </tr>
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:10px;"><b>Cliente:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:10px; font-weight:bold;">{esc(pedido.get('customer_name') or 'Consumidor final')}</td>
          </tr>
          {delivery_meta}
          <tr>
            <td style="color:{COLOR_BROWN_MUTED}; font-size:10px;"><b>Pago:</b></td>
            <td style="text-align:right; color:{COLOR_BROWN}; font-size:10px;">{esc(pedido.get('medio_pago') or 'Efectivo')}</td>
          </tr>
        </table>
      </td>
    </tr>

    <!-- Tabla de ítems -->
    <tr>
      <td style="padding:6px 12px 8px 12px;">
        <table width="100%" cellspacing="0" cellpadding="2">
          <tr style="background:{COLOR_CREAM_LIGHT};">
            <td style="font-size:9.5px; font-weight:bold; color:{COLOR_BROWN}; padding:4px 2px;">ÍTEM</td>
            <td style="font-size:9.5px; font-weight:bold; color:{COLOR_BROWN}; padding:4px; text-align:center;">CANT.</td>
            <td style="font-size:9.5px; font-weight:bold; color:{COLOR_BROWN}; padding:4px 2px; text-align:right;">IMPORTE</td>
          </tr>
          {''.join(item_rows)}
        </table>
      </td>
    </tr>

    <!-- Totales -->
    <tr>
      <td style="padding:8px 12px; background:{COLOR_CREAM}; border-top:1.5px solid {COLOR_ORANGE};">
        <table width="100%" cellspacing="0" cellpadding="1">
          <tr>
            <td style="font-size:10.5px; color:{COLOR_BROWN}; padding:2px 0;">Subtotal</td>
            <td style="text-align:right; font-size:10.5px; color:{COLOR_BROWN}; font-weight:bold; padding:2px 0;">{format_money(pedido.get('subtotal', 0))}</td>
          </tr>
          {delivery_total_row}
          <tr>
            <td style="font-size:14px; font-weight:900; color:{COLOR_BROWN}; padding-top:4px; border-top:1px solid {COLOR_BORDER};">TOTAL</td>
            <td style="text-align:right; font-size:15px; font-weight:900; color:{COLOR_ORANGE}; padding-top:4px; border-top:1px solid {COLOR_BORDER};">{format_money(pedido.get('total', 0))}</td>
          </tr>
        </table>
      </td>
    </tr>

    <!-- Pie -->
    <tr>
      <td style="padding:10px 12px; text-align:center; background:#FFFFFF;">
        <div style="font-size:11px; font-weight:bold; color:{COLOR_BROWN};">{pie_html}</div>
        <div style="font-size:9px; color:{COLOR_BROWN_MUTED}; margin-top:3px;">
          {esc(nombre_local)} — {esc(APP_SLOGAN)}
        </div>
      </td>
    </tr>
    <tr>
      <td style="background:{COLOR_YELLOW}; height:5px; font-size:1px;">&nbsp;</td>
    </tr>
  </table>
</body>
</html>
"""


class TicketPrinter:
    """Genera y envía a imprimir los dos tickets al cobrar, usando la configuración de Ajustes."""

    def __init__(self, parent_widget):
        self.parent = parent_widget
        self.config = self._cargar_config()

    # ------------------------------------------------------------------
    def _cargar_config(self):
        conn = get_connection()
        cur = conn.cursor()
        cfg = {}
        for key in (
            "nombre_local", "texto_ticket_header", "texto_ticket_pie",
            "impresora_ticket", "impresora_comanda", "logo_bytes",
        ):
            row = cur.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            cfg[key] = row["value"] if row else None
        conn.close()
        return cfg

    def _nombre_local(self):
        return self.config.get("nombre_local") or APP_NAME

    def _texto_header(self):
        return self.config.get("texto_ticket_header") or "GULALA - Burritos y Combos"

    def _texto_pie(self):
        return self.config.get("texto_ticket_pie") or "¡Gracias por tu compra!"

    # ------------------------------------------------------------------
    def imprimir_doble(self, pedido, order_number):
        ok_cliente = self._imprimir_con_impresora(
            self._html_ticket_cliente(pedido, order_number),
            self.config.get("impresora_ticket") or "",
            "Ticket Cliente",
            es_html=True,
        )
        ok_cocina = self._imprimir_con_impresora(
            self._texto_comanda_cocina(pedido, order_number),
            self.config.get("impresora_comanda") or "",
            "Comanda Cocina",
            es_html=False,
        )
        return ok_cliente and ok_cocina

    # ------------------------------------------------------------------
    def _imprimir_con_impresora(self, contenido, nombre_impresora, tipo, es_html=False):
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if nombre_impresora:
            printer.setPrinterName(nombre_impresora)
        printer.setPageMargins(QMarginsF(8, 8, 8, 8), QPageLayout.Unit.Millimeter)

        dialog = QPrintDialog(printer, self.parent)
        if dialog.exec() != dialog.DialogCode.Accepted:
            nombre_archivo = (
                f"respaldo_{tipo.replace(' ', '_')}_"
                f"{QDateTime.currentDateTime().toString('yyyyMMdd_hhmmss')}.pdf"
            )
            os.makedirs(PDF_BACKUP_DIR, exist_ok=True)
            ruta = os.path.join(PDF_BACKUP_DIR, nombre_archivo)
            printer.setOutputFileName(ruta)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)

        doc = QTextDocument()
        if es_html:
            doc.setHtml(contenido)
        else:
            doc.setPlainText(contenido)
        doc.print(printer)
        return True

    # ------------------------------------------------------------------
    def _html_ticket_cliente(self, pedido, order_number):
        logo_b64 = cargar_logo_base64(self.config.get("logo_bytes"))
        return construir_html_ticket_cliente(
            pedido=pedido,
            order_number=order_number,
            nombre_local=self._nombre_local(),
            texto_header=self._texto_header(),
            texto_pie=self._texto_pie(),
            logo_b64=logo_b64,
        )

    # ------------------------------------------------------------------
    def _texto_comanda_cocina(self, pedido, order_number):
        lineas = []
        ancho = 40
        num_fmt = f"#{int(order_number):04d}" if str(order_number).isdigit() else f"#{order_number}"
        lineas.append("=" * ancho)
        lineas.append(self._nombre_local().upper().center(ancho))
        lineas.append("COMANDA DE COCINA".center(ancho))
        lineas.append("=" * ancho)
        lineas.append(f"Comanda: {num_fmt}")
        lineas.append(f"Fecha:   {QDateTime.currentDateTime().toString('dd/MM/yyyy hh:mm')}")
        lineas.append(f"Cliente: {pedido.get('customer_name') or 'Consumidor final'}")
        if (pedido.get("km_delivery") or 0) > 0:
            lineas.append(f"MODALIDAD: DELIVERY ({pedido['km_delivery']:g} km)")
        else:
            lineas.append("MODALIDAD: MOSTRADOR")
        if pedido.get("observaciones"):
            lineas.append("-" * ancho)
            lineas.append("OBSERVACIONES:")
            lineas.append(f"  {pedido['observaciones']}")
        lineas.append("-" * ancho)
        lineas.append("DETALLE DE PREPARACIÓN:")
        lineas.append("-" * ancho)
        for it in pedido.get("items", []):
            nombre = it.get("nombre", "")
            if it.get("opcion_proteina"):
                nombre += f" [{it['opcion_proteina'].upper()}]"
            lineas.append(f">> {it.get('qty', 1)}x {nombre}")
            if it.get("excluded_ingredient_names"):
                lineas.append(f"   SIN: {', '.join(it['excluded_ingredient_names'])}")
            if it.get("added_ingredient_names"):
                lineas.append(f"   AGREGAR: {', '.join(it['added_ingredient_names'])}")
            if it.get("side_nombre"):
                lineas.append(f"   Acomp.: {it['side_nombre']}")
            if it.get("drink_nombre"):
                lineas.append(f"   Bebida: {it['drink_nombre']}")
            for ex in it.get("extras", []):
                lineas.append(f"   EXTRA: {ex['nombre']}")
            if it.get("nota_cocina"):
                lineas.append(f"   NOTA: {it['nota_cocina']}")
            lineas.append("")
        lineas.append("-" * ancho)
        lineas.append(f"TOTAL: {format_money(pedido.get('total', 0))}   |   Pago: {pedido.get('medio_pago', 'Efectivo')}")
        lineas.append("=" * ancho)
        lineas.append("")
        return "\n".join(lineas)
