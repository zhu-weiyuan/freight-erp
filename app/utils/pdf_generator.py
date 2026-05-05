"""PDF 单证生成器（提单、装箱单、报关委托书模板）。支持中英文。"""
import io
import os
from datetime import date, datetime
from typing import Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT


# --- 字体注册 ---

_CN_FONT_NAME = "SimHei"
_CN_FONT_PATH = os.environ.get("CN_FONT_PATH", r"C:\Windows\Fonts\simhei.ttf")
_CN_FONT_REGISTERED = False


def _register_cn_font():
    """注册中文字体（幂等）。"""
    global _CN_FONT_REGISTERED
    if _CN_FONT_REGISTERED:
        return
    try:
        if os.path.exists(_CN_FONT_PATH):
            pdfmetrics.registerFont(TTFont(_CN_FONT_NAME, _CN_FONT_PATH))
        else:
            # Fallback: 尝试其他常见路径
            for path in ["/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", "/usr/share/fonts/simhei.ttf"]:
                if os.path.exists(path):
                    pdfmetrics.registerFont(TTFont(_CN_FONT_NAME, path))
                    break
        _CN_FONT_REGISTERED = True
    except ValueError:
        # Already registered
        _CN_FONT_REGISTERED = True


def _get_font(is_cn: bool):
    """获取字体名称。"""
    return _CN_FONT_NAME if is_cn else "Helvetica"


def _get_font_bold(is_cn: bool):
    """获取粗体字体名称（中文字体无 Bold 变体，用同一字体）。"""
    return _CN_FONT_NAME if is_cn else "Helvetica-Bold"


def _make_style(text, is_cn: bool, bold: bool = False, size: float = 9):
    """创建段落样式。"""
    name = f"s_{is_cn}_{bold}_{size}"
    font = _get_font_bold(is_cn) if bold else _get_font(is_cn)
    try:
        style = ParagraphStyle(name, fontName=font, fontSize=size, alignment=TA_LEFT)
    except Exception:
        style = ParagraphStyle(name, fontName="Helvetica", fontSize=size, alignment=TA_LEFT)
    return style


# --- 模板数据构建器 ---

def _build_bl_data(data: dict, is_cn: bool) -> dict:
    """构建提单模板数据。"""
    if is_cn:
        return {
            "title": "提 单",
            "bl_no_label": "提单号:",
            "vessel_label": "船名:",
            "voyage_label": "航次:",
            "shipper_label": "发货人:",
            "consignee_label": "收货人:",
            "notify_label": "通知方:",
            "pol_label": "装货港:",
            "pod_label": "卸货港:",
            "container_label": "集装箱信息:",
            "cargo_label": "货物描述:",
            "pieces_label": "件数:",
            "weight_label": "毛重(kg):",
            "volume_label": "体积(CBM):",
        }
    return {
        "title": "BILL OF LADING",
        "bl_no_label": "B/L No:",
        "vessel_label": "Vessel:",
        "voyage_label": "Voyage:",
        "shipper_label": "SHIPPER:",
        "consignee_label": "CONSIGNEE:",
        "notify_label": "NOTIFY PARTY:",
        "pol_label": "POL:",
        "pod_label": "POD:",
        "container_label": "CONTAINER DETAILS:",
        "cargo_label": "CARGO DESCRIPTION:",
        "pieces_label": "Pieces:",
        "weight_label": "Weight(kg):",
            "volume_label": "Volume(CBM):",
    }


def _build_packing_data(data: dict, is_cn: bool) -> dict:
    """构建装箱单模板数据。"""
    if is_cn:
        return {
            "title": "装 箱 单",
            "packing_no_label": "装箱单号:",
            "date_label": "日期:",
            "shipper_label": "发货人:",
            "consignee_label": "收货人:",
            "pol_label": "起运港:",
            "pod_label": "目的港:",
            "vessel_label": "船名航次:",
            "table_headers": ["序号", "箱号", "封条号", "箱型", "货物描述", "件数", "毛重(kg)", "体积(CBM)"],
            "total_label": "合计",
        }
    return {
        "title": "PACKING LIST",
        "packing_no_label": "Packing No:",
        "date_label": "Date:",
        "shipper_label": "Shipper:",
        "consignee_label": "Consignee:",
        "pol_label": "POL:",
        "pod_label": "POD:",
        "vessel_label": "Vessel/Voyage:",
        "table_headers": ["No.", "Container No.", "Seal No.", "Type", "Description", "Pcs", "G.W.(kg)", "CBM"],
        "total_label": "TOTAL",
    }


def _build_customs_data(data: dict, is_cn: bool) -> dict:
    """构建报关委托书模板数据。"""
    if is_cn:
        return {
            "title": "报 关 委 托 书",
            "ref_label": "委托编号:",
            "date_label": "日期:",
            "principal_label": "委托人（进出口商）:",
            "broker_label": "受托报关行:",
            "decl_label": "申报要素:",
            "hs_code_label": "HS编码:",
            "value_label": "申报价值:",
            "country_label": "原产国/贸易国:",
            "goods_label": "货物信息:",
            "table_headers": ["序号", "商品名称", "HS编码", "数量", "单价", "总价", "原产国"],
            "total_label": "合计",
        }
    return {
        "title": "CUSTOMS DECLARATION",
        "ref_label": "Reference No:",
        "date_label": "Date:",
        "principal_label": "Principal (Importer/Exporter):",
        "broker_label": "Customs Broker:",
        "decl_label": "Declaration Details:",
            "hs_code_label": "HS Code:",
            "value_label": "Declared Value:",
            "country_label": "Country of Origin/Trade:",
            "goods_label": "Goods Information:",
            "table_headers": ["No.", "Description", "HS Code", "Qty", "Unit Price", "Total", "Origin"],
            "total_label": "TOTAL",
    }


# --- PDF 生成函数 ---

def _generate_platypus_pdf(title: str, content_elements: list, is_cn: bool) -> bytes:
    """使用 platypus 框架生成 PDF（支持表格）。"""
    _register_cn_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                             topMargin=15 * mm, bottomMargin=15 * mm)

    styles = getSampleStyleSheet()
    cn_font = _get_font(is_cn)

    # 标题样式
    title_style = ParagraphStyle(
        "CustomTitle", fontName=_get_font_bold(is_cn), fontSize=16,
        alignment=TA_CENTER, spaceAfter=20 * mm
    )
    styles.add(title_style)

    story = [Paragraph(title, title_style), Spacer(1, 5 * mm)]
    story.extend(content_elements)
    doc.build(story)
    buf.seek(0)
    return buf.getvalue()


def generate_bl_pdf(data: dict, language: str = "en") -> bytes:
    """Generate Bill of Lading PDF.

    data keys: bl_no, shipper, consignee, notify_party, vessel, voyage,
                pol, pod, container_no, seal_no, cargo_description,
                total_weight, total_volume, piece_count
    """
    _register_cn_font()
    is_cn = language == "zh"
    labels = _build_bl_data(data, is_cn)
    font_name = _get_font(is_cn)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                             topMargin=15 * mm, bottomMargin=15 * mm)

    styles = getSampleStyleSheet()

    # Title
    title_style = ParagraphStyle("DocTitle", fontName=_get_font_bold(is_cn), fontSize=16, alignment=TA_CENTER)

    body_style = ParagraphStyle("Body", fontName=font_name, fontSize=9)
    bold_style = ParagraphStyle("Bold", fontName=_get_font_bold(is_cn), fontSize=9)
    small_style = ParagraphStyle("Small", fontName=font_name, fontSize=7, alignment=TA_CENTER)

    story = [Paragraph(labels["title"], title_style), Spacer(1, 8 * mm)]

    # Header row
    header_data = [
        [Paragraph(f"{labels['bl_no_label']} {data.get('bl_no', 'N/A')}", bold_style)],
    ]
    header_table = Table(header_data, colWidths=[170 * mm])
    story.append(header_table)
    story.append(Spacer(1, 4 * mm))

    # Parties section as table
    party_data = [
        [Paragraph(labels["shipper_label"], bold_style), Paragraph(data.get("shipper", ""), body_style)],
        [Paragraph(labels["consignee_label"], bold_style), Paragraph(data.get("consignee", ""), body_style)],
        [Paragraph(labels["notify_label"], bold_style), Paragraph(data.get("notify_party", ""), body_style)],
    ]
    party_table = Table(party_data, colWidths=[50 * mm, 120 * mm])
    story.append(party_table)
    story.append(Spacer(1, 6 * mm))

    # Route info
    route_row = f"{labels['pol_label']} {data.get('pol', '')}  |  {labels['pod_label']} {data.get('pod', '')}"
    story.append(Paragraph(route_row, body_style))
    story.append(Spacer(1, 6 * mm))

    # Container & cargo
    container_info = f"{labels['container_label']} No: {data.get('container_no', '')} | Seal: {data.get('seal_no', '')}"
    story.append(Paragraph(container_info, body_style))
    story.append(Spacer(1, 4 * mm))

    cargo_info = f"{labels['cargo_label']} {data.get('cargo_description', '')}"
    story.append(Paragraph(cargo_info, body_style))
    story.append(Spacer(1, 6 * mm))

    # Summary
    summary = (f"{labels['pieces_label']} {data.get('piece_count', '')}  |  "
               f"{labels['weight_label']} {data.get('total_weight', '')}  |  "
               f"{labels['volume_label']} {data.get('total_volume', '')}")
    story.append(Paragraph(summary, bold_style))

    # Footer
    footer_text = "Generated by FreightFlow ERP" if not is_cn else "由 FreightFlow ERP 生成"
    story.append(Spacer(1, 40 * mm))
    story.append(Paragraph(footer_text, small_style))

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()


def generate_packing_list_pdf(data: dict, language: str = "en") -> bytes:
    """Generate Packing List PDF.

    data keys: packing_no, date, shipper, consignee, pol, pod, vessel, voyage,
                containers[]: [{container_no, seal_no, type, description, pieces, weight, volume}]
    """
    _register_cn_font()
    is_cn = language == "zh"
    labels = _build_packing_data(data, is_cn)

    body_style = ParagraphStyle("Body", fontName=_get_font(is_cn), fontSize=8)
    bold_style = ParagraphStyle("Bold", fontName=_get_font_bold(is_cn), fontSize=8)
    title_style = ParagraphStyle("DocTitle2", fontName=_get_font_bold(is_cn), fontSize=14, alignment=TA_CENTER)

    elements = [Paragraph(labels["title"], title_style), Spacer(1, 6 * mm)]

    # Header info
    elements.append(Paragraph(f"{labels['packing_no_label']} {data.get('packing_no', '')}", bold_style))
    elements.append(Paragraph(f"{labels['date_label']} {data.get('date', '')}", body_style))
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph(f"{labels['shipper_label']} {data.get('shipper', '')}", body_style))
    elements.append(Paragraph(f"{labels['consignee_label']} {data.get('consignee', '')}", body_style))
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph(f"{labels['pol_label']} {data.get('pol', '')} → {labels['pod_label']} {data.get('pod', '')}", body_style))
    elements.append(Paragraph(f"{labels['vessel_label']} {data.get('vessel', '')} / {data.get('voyage', '')}", body_style))
    elements.append(Spacer(1, 6 * mm))

    # Container table
    containers = data.get("containers", [])
    headers = [Paragraph(h, bold_style) for h in labels["table_headers"]]
    col_widths = [15 * mm, 28 * mm, 22 * mm, 15 * mm, 45 * mm, 12 * mm, 15 * mm, 15 * mm]

    table_data = [headers]
    for i, c in enumerate(containers):
        row = [
            Paragraph(str(i + 1), body_style),
            Paragraph(str(c.get("container_no", "")), body_style),
            Paragraph(str(c.get("seal_no", "")), body_style),
            Paragraph(str(c.get("type", "")), body_style),
            Paragraph(str(c.get("description", "")), body_style),
            Paragraph(str(c.get("pieces", "")), body_style),
            Paragraph(f"{c.get('weight', 0):.2f}", body_style),
            Paragraph(f"{c.get('volume', 0):.2f}", body_style),
        ]
        table_data.append(row)

    # Total row
    total_pieces = sum(c.get("pieces", 0) for c in containers)
    total_weight = sum(c.get("weight", 0) for c in containers)
    total_volume = sum(c.get("volume", 0) for c in containers)
    total_row = [
        Paragraph(labels["total_label"], bold_style), "", "", "", "",
        Paragraph(str(total_pieces), bold_style),
        Paragraph(f"{total_weight:.2f}", bold_style),
        Paragraph(f"{total_volume:.2f}", bold_style),
    ]
    table_data.append(total_row)

    table = Table(table_data, colWidths=col_widths,
                  rowHeights=[12 * mm] + [10 * mm] * len(containers) + [12 * mm])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), "#E8E8E8"),
        ("GRID", (0, 0), (-1, -1), 0.5, "#999999"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]
    table.setStyle(TableStyle(style_cmds))
    elements.append(table)

    return _generate_platypus_pdf(labels["title"], elements, is_cn)


def generate_customs_declaration_pdf(data: dict, language: str = "en") -> bytes:
    """Generate Customs Declaration PDF.

    data keys: ref_no, date, principal_name, broker_name, hs_code, declared_value,
                trade_country, goods[]: [{description, hs_code, quantity, unit_price, total, origin}]
    """
    _register_cn_font()
    is_cn = language == "zh"
    labels = _build_customs_data(data, is_cn)

    body_style = ParagraphStyle("Body2", fontName=_get_font(is_cn), fontSize=8)
    bold_style = ParagraphStyle("Bold2", fontName=_get_font_bold(is_cn), fontSize=8)
    title_style = ParagraphStyle("DocTitle3", fontName=_get_font_bold(is_cn), fontSize=14, alignment=TA_CENTER)

    elements = [Paragraph(labels["title"], title_style), Spacer(1, 6 * mm)]

    # Header info
    elements.append(Paragraph(f"{labels['ref_label']} {data.get('ref_no', '')}", bold_style))
    elements.append(Paragraph(f"{labels['date_label']} {data.get('date', '')}", body_style))
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph(f"{labels['principal_label']} {data.get('principal_name', '')}", body_style))
    elements.append(Paragraph(f"{labels['broker_label']} {data.get('broker_name', '')}", body_style))
    elements.append(Spacer(1, 6 * mm))

    # Goods table
    goods = data.get("goods", [])
    headers = [Paragraph(h, bold_style) for h in labels["table_headers"]]
    col_widths = [12 * mm, 40 * mm, 22 * mm, 15 * mm, 18 * mm, 18 * mm, 20 * mm]

    table_data = [headers]
    for i, g in enumerate(goods):
        row = [
            Paragraph(str(i + 1), body_style),
            Paragraph(str(g.get("description", "")), body_style),
            Paragraph(str(g.get("hs_code", "")), body_style),
            Paragraph(str(g.get("quantity", "")), body_style),
            Paragraph(f"{g.get('unit_price', 0):.2f}", body_style),
            Paragraph(f"{g.get('total', 0):.2f}", body_style),
            Paragraph(str(g.get("origin", "")), body_style),
        ]
        table_data.append(row)

    # Total row
    total_value = sum(g.get("total", 0) for g in goods)
    total_row = [
        Paragraph(labels["total_label"], bold_style), "", "", "", "",
        Paragraph(f"{total_value:.2f}", bold_style), "",
    ]
    table_data.append(total_row)

    table = Table(table_data, colWidths=col_widths,
                  rowHeights=[12 * mm] + [10 * mm] * len(goods) + [12 * mm])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), "#E8E8E8"),
        ("GRID", (0, 0), (-1, -1), 0.5, "#999999"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]
    table.setStyle(TableStyle(style_cmds))
    elements.append(table)

    return _generate_platypus_pdf(labels["title"], elements, is_cn)


def generate_invoice_pdf(data: dict, language: str = "en") -> bytes:
    """Generate invoice PDF (enhanced with Chinese support).

    data keys: invoice_no, company_name, customer_name, lines[], total, currency
    """
    _register_cn_font()
    is_cn = language == "zh"
    title = "商业发票" if is_cn else "COMMERCIAL INVOICE"

    body_style = ParagraphStyle("Body3", fontName=_get_font(is_cn), fontSize=8)
    bold_style = ParagraphStyle("Bold3", fontName=_get_font_bold(is_cn), fontSize=8)
    title_style = ParagraphStyle("DocTitle4", fontName=_get_font_bold(is_cn), fontSize=14, alignment=TA_CENTER)

    elements = [Paragraph(title, title_style), Spacer(1, 6 * mm)]

    elements.append(Paragraph(f"发票号: {data.get('invoice_no', '')}" if is_cn else f"Invoice No: {data.get('invoice_no', '')}", bold_style))
    elements.append(Paragraph(f"币种: {data.get('currency', 'USD')}" if is_cn else f"Currency: {data.get('currency', 'USD')}", body_style))
    elements.append(Spacer(1, 4 * mm))

    from_label = "发货方:" if is_cn else "From:"
    to_label = "收货方:" if is_cn else "To:"
    elements.append(Paragraph(f"{from_label} {data.get('company_name', '')}", body_style))
    elements.append(Paragraph(f"{to_label} {data.get('customer_name', '')}", body_style))
    elements.append(Spacer(1, 6 * mm))

    # Lines table
    lines = data.get("lines", [])
    desc_header = "描述" if is_cn else "Description"
    qty_header = "数量" if is_cn else "Qty"
    price_header = "单价" if is_cn else "Unit Price"
    amount_header = "金额" if is_cn else "Amount"
    headers = [Paragraph(h, bold_style) for h in [desc_header, qty_header, price_header, amount_header]]
    col_widths = [80 * mm, 25 * mm, 35 * mm, 35 * mm]

    table_data = [headers]
    for line in lines:
        row = [
            Paragraph(str(line.get("description", "")), body_style),
            Paragraph(str(line.get("quantity", "")), body_style),
            Paragraph(f"{line.get('unit_price', 0):.2f}", body_style),
            Paragraph(f"{line.get('amount', 0):.2f}", body_style),
        ]
        table_data.append(row)

    # Total row
    total_label = "合计" if is_cn else "TOTAL"
    total_row = [Paragraph(total_label, bold_style), "", "", Paragraph(f"{data.get('total', 0):.2f}", bold_style)]
    table_data.append(total_row)

    table = Table(table_data, colWidths=col_widths,
                  rowHeights=[12 * mm] + [10 * mm] * len(lines) + [12 * mm])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), "#E8E8E8"),
        ("GRID", (0, 0), (-1, -1), 0.5, "#999999"),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]
    table.setStyle(TableStyle(style_cmds))
    elements.append(table)

    return _generate_platypus_pdf(title, elements, is_cn)


# --- 统一分发 ---

GENERATORS = {
    "bill_of_lading": generate_bl_pdf,
    "commercial_invoice": generate_invoice_pdf,
    "packing_list": generate_packing_list_pdf,
    "customs_declaration": generate_customs_declaration_pdf,
}


def generate_document_pdf(doc_type: str, data: dict, language: str = "en") -> Optional[bytes]:
    """统一 PDF 生成入口。

    Args:
        doc_type: 单证类型 (bill_of_lading / commercial_invoice / packing_list / customs_declaration)
        data: 模板数据
        language: 'en' 或 'zh'

    Returns:
        PDF bytes 或 None（不支持的类型）
    """
    generator = GENERATORS.get(doc_type)
    if not generator:
        return None
    return generator(data, language=language)
