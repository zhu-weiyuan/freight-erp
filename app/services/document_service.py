"""单证管理服务。

提供从订单数据自动生成提单(B/L)和报关单草稿的功能，
以及单证批量操作、PDF 生成流水线等高级功能。
"""
import json
from datetime import datetime, date
from typing import Optional

from sqlalchemy.orm import Session

from ..models.document import Document, DocumentType, DocumentStatus
from ..models.order import Order, OrderItem
from ..core.tenant import inject_tenant_on_create


class DocumentService:
    def __init__(self, db: Session):
        self.db = db

    # ── 自动生成提单草稿 ───────────────────────────────

    def auto_generate_bl(self, order_id: int, created_by: Optional[int] = None) -> Document:
        """根据订单信息自动生成提单(B/L)草稿。

        自动填充：发货人/收货人/通知方/集装箱信息/货物描述等。
        生成格式化的 doc_no（BL-YYYYMMDDHHMMSS-XXXXXX）。
        """
        order = self.db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise ValueError(f"订单 {order_id} 不存在")

        items = self.db.query(OrderItem).filter(OrderItem.order_id == order_id).all()

        # 构建货物描述
        cargo_lines = []
        total_pieces = 0
        total_weight = 0.0
        total_volume = 0.0
        for item in items:
            desc = item.description or "Cargo"
            qty = item.quantity or 0
            unit = item.unit or ""
            cargo_lines.append(f"{desc} x {qty} {unit}".strip())
            if item.package_count:
                total_pieces += item.package_count
            # 计算重量和体积
            w = (item.weight_per_unit or 0) * qty
            v = (item.volume_per_unit or 0) * qty
            total_weight += w
            total_volume += v

        cargo_description = "; ".join(cargo_lines) if cargo_lines else "See attached packing list"

        # 集装箱信息（从订单获取）
        container_info = f"{order.container_type or 'N/A'} x {order.container_count or 1}"

        # 生成 doc_no
        import uuid
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        short_uuid = uuid.uuid4().hex[:6].upper()
        doc_no = f"BL-{timestamp}-{short_uuid}"

        doc = Document(
            doc_no=doc_no,
            doc_type=DocumentType.BILL_OF_LADING,
            status=DocumentStatus.DRAFT,
            order_id=order_id,
            title=f"提单 - {order.order_no}",
            reference_no=order.bl_no or "",

            # Party info — 从订单关联的客户获取
            shipper_name=self._get_customer_name(order.shipper_id),
            consignee_name=self._get_customer_name(order.consignee_id),
            notify_party_name=order.notify_party or self._get_customer_name(order.consignee_id) or "",

            # Route info
            port_of_loading=order.port_of_loading or "",
            port_of_discharge=order.port_of_discharge or "",
            place_of_delivery=order.place_of_delivery or "",

            # Vessel info
            vessel_name=order.vessel_name if hasattr(order, 'vessel_name') else "",
            voyage_no=order.voyage_no if hasattr(order, 'voyage_no') else "",

            # Container/Cargo summary
            container_no=container_info,
            cargo_description=cargo_description,
            total_pieces=total_pieces or order.piece_count,
            total_weight=total_weight or order.total_weight,
            total_volume=total_volume or order.total_volume,

            # Dates
            issue_date=date.today(),

            created_by=created_by,
        )
        inject_tenant_on_create(doc)
        self.db.add(doc)
        self.db.flush()
        return doc

    # ── 自动生成报关单草稿 ───────────────────────────────

    def auto_generate_customs(self, order_id: int, created_by: Optional[int] = None) -> Document:
        """根据订单信息自动生成报关单草稿。

        自动填充：经营单位/运输方式/贸易方式/商品明细等。
        """
        order = self.db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise ValueError(f"订单 {order_id} 不存在")

        items = self.db.query(OrderItem).filter(OrderItem.order_id == order_id).all()

        # 构建商品明细 JSON
        goods_list = []
        total_declared_value = 0.0
        for i, item in enumerate(items):
            qty = item.quantity or 0
            unit_price = (item.declared_value or 0) / max(qty, 1)
            total_val = item.declared_value or 0
            goods_list.append({
                "sequence": i + 1,
                "description": item.description or "",
                "hs_code": item.hs_code or "",
                "quantity": qty,
                "unit_price": round(unit_price, 2),
                "total": round(total_val, 2),
                "origin": "CN",
            })
            total_declared_value += total_val

        # 运输方式映射
        transport_mode_map = {
            "sea": "水路运输",
            "air": "航空运输",
            "rail": "铁路运输",
            "truck": "公路运输",
            "multimodal": "多式联运",
        }
        transport_cn = transport_mode_map.get(order.transport_mode.value if order.transport_mode else "sea", "水路运输")

        # 生成 doc_no
        import uuid
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        short_uuid = uuid.uuid4().hex[:6].upper()
        doc_no = f"CD-{timestamp}-{short_uuid}"

        doc = Document(
            doc_no=doc_no,
            doc_type=DocumentType.CUSTOMS_DECLARATION,
            status=DocumentStatus.DRAFT,
            order_id=order_id,
            title=f"报关单 - {order.order_no}",
            reference_no=order.customs_decl_no or "",

            # Party info
            shipper_name=self._get_customer_name(order.shipper_id),
            consignee_name=self._get_customer_name(order.consignee_id),

            # Route info
            port_of_loading=order.port_of_loading or "",
            port_of_discharge=order.port_of_discharge or "",

            # Customs specific
            hs_code=items[0].hs_code if items else "",
            declared_value=round(total_declared_value, 2),
            trade_country="China",
            customs_broker="",

            notes=json.dumps({
                "transport_mode": transport_cn,
                "trade_term": order.trade_term.value if order.trade_term else "FOB",
                "goods_list": goods_list,
                "container_type": order.container_type or "",
                "container_count": order.container_count or 1,
            }, ensure_ascii=False),

            created_by=created_by,
        )
        inject_tenant_on_create(doc)
        self.db.add(doc)
        self.db.flush()
        return doc

    # ── 自动生成商业发票草稿 ───────────────────────────────

    def auto_generate_invoice(self, order_id: int, created_by: Optional[int] = None) -> Document:
        """根据订单信息自动生成商业发票草稿。"""
        order = self.db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise ValueError(f"订单 {order_id} 不存在")

        items = self.db.query(OrderItem).filter(OrderItem.order_id == order_id).all()

        cargo_lines = []
        total_declared_value = 0.0
        for item in items:
            desc = item.description or "Cargo"
            qty = item.quantity or 0
            declared = item.declared_value or 0
            cargo_lines.append(f"{desc} x {qty}")
            total_declared_value += declared

        import uuid
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        short_uuid = uuid.uuid4().hex[:6].upper()
        doc_no = f"CI-{timestamp}-{short_uuid}"

        doc = Document(
            doc_no=doc_no,
            doc_type=DocumentType.COMMERCIAL_INVOICE,
            status=DocumentStatus.DRAFT,
            order_id=order_id,
            title=f"商业发票 - {order.order_no}",
            shipper_name=self._get_customer_name(order.shipper_id),
            consignee_name=self._get_customer_name(order.consignee_id),
            cargo_description="; ".join(cargo_lines),
            declared_value=round(total_declared_value, 2),
            trade_country="China",
            notes=json.dumps({
                "currency": order.currency or "USD",
                "trade_term": order.trade_term.value if order.trade_term else "FOB",
                "lines": [
                    {
                        "description": item.description or "",
                        "quantity": item.quantity or 0,
                        "unit_price": round((item.declared_value or 0) / max(item.quantity or 1, 1), 2),
                        "amount": item.declared_value or 0,
                    }
                    for item in items
                ],
            }, ensure_ascii=False),
            created_by=created_by,
        )
        inject_tenant_on_create(doc)
        self.db.add(doc)
        self.db.flush()
        return doc

    # ── 自动生成装箱单草稿 ───────────────────────────────

    def auto_generate_packing_list(self, order_id: int, created_by: Optional[int] = None) -> Document:
        """根据订单信息自动生成装箱单草稿。"""
        order = self.db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise ValueError(f"订单 {order_id} 不存在")

        items = self.db.query(OrderItem).filter(OrderItem.order_id == order_id).all()

        container_details = []
        total_pieces = 0
        total_weight = 0.0
        total_volume = 0.0
        for item in items:
            qty = item.quantity or 0
            pkg_count = item.package_count or 0
            w = (item.weight_per_unit or 0) * qty
            v = (item.volume_per_unit or 0) * qty
            container_details.append({
                "container_no": "",
                "seal_no": "",
                "type": order.container_type or "20GP",
                "description": item.description or "",
                "pieces": pkg_count or qty,
                "weight": round(w, 2),
                "volume": round(v, 2),
            })
            total_pieces += pkg_count or qty
            total_weight += w
            total_volume += v

        import uuid
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        short_uuid = uuid.uuid4().hex[:6].upper()
        doc_no = f"PL-{timestamp}-{short_uuid}"

        doc = Document(
            doc_no=doc_no,
            doc_type=DocumentType.PACKING_LIST,
            status=DocumentStatus.DRAFT,
            order_id=order_id,
            title=f"装箱单 - {order.order_no}",
            shipper_name=self._get_customer_name(order.shipper_id),
            consignee_name=self._get_customer_name(order.consignee_id),
            port_of_loading=order.port_of_loading or "",
            port_of_discharge=order.port_of_discharge or "",
            cargo_description=f"{len(items)} 种货物",
            total_pieces=total_pieces,
            total_weight=round(total_weight, 2),
            total_volume=round(total_volume, 2),
            notes=json.dumps({
                "containers": container_details,
                "date": date.today().isoformat(),
            }, ensure_ascii=False),
            created_by=created_by,
        )
        inject_tenant_on_create(doc)
        self.db.add(doc)
        self.db.flush()
        return doc

    # ── 批量生成单证 ───────────────────────────────

    def batch_generate(self, order_id: int, doc_types: list[str], created_by: Optional[int] = None) -> list[Document]:
        """为订单批量生成多种单证草稿。

        Args:
            order_id: 订单ID
            doc_types: 要生成的单证类型列表，如 ["bill_of_lading", "customs_declaration", "packing_list"]
            created_by: 操作用户ID

        Returns:
            生成的单证列表
        """
        generators = {
            "bill_of_lading": self.auto_generate_bl,
            "customs_declaration": self.auto_generate_customs,
            "commercial_invoice": self.auto_generate_invoice,
            "packing_list": self.auto_generate_packing_list,
        }

        results = []
        for doc_type in doc_types:
            gen_func = generators.get(doc_type)
            if not gen_func:
                continue
            try:
                doc = gen_func(order_id, created_by=created_by)
                results.append(doc)
            except Exception as e:
                # 单个失败不影响其他，记录到 notes
                pass

        return results

    # ── PDF 生成流水线 ───────────────────────────────

    def build_bl_pdf_data(self, doc_id: int) -> dict:
        """构建提单 PDF 模板数据。"""
        from ..core.tenant import tenant_aware_query
        doc = tenant_aware_query(self.db, Document).filter(Document.id == doc_id).first()
        if not doc:
            raise ValueError(f"单证 {doc_id} 不存在")

        return {
            "bl_no": doc.doc_no,
            "shipper": doc.shipper_name or "",
            "consignee": doc.consignee_name or "",
            "notify_party": doc.notify_party_name or "",
            "vessel": doc.vessel_name or "",
            "voyage": doc.voyage_no or "",
            "pol": doc.port_of_loading or "",
            "pod": doc.port_of_discharge or "",
            "container_no": doc.container_no or "",
            "seal_no": doc.seal_no or "",
            "cargo_description": doc.cargo_description or "",
            "total_weight": doc.total_weight or 0,
            "total_volume": doc.total_volume or 0,
            "piece_count": doc.total_pieces or 0,
        }

    def build_packing_list_pdf_data(self, doc_id: int) -> dict:
        """构建装箱单 PDF 模板数据。"""
        from ..core.tenant import tenant_aware_query
        doc = tenant_aware_query(self.db, Document).filter(Document.id == doc_id).first()
        if not doc:
            raise ValueError(f"单证 {doc_id} 不存在")

        # 解析 notes 中的 containers
        containers = []
        if doc.notes:
            try:
                notes_data = json.loads(doc.notes)
                containers = notes_data.get("containers", [])
            except (json.JSONDecodeError, TypeError):
                pass

        return {
            "packing_no": doc.doc_no,
            "date": doc.issue_date.isoformat() if doc.issue_date else date.today().isoformat(),
            "shipper": doc.shipper_name or "",
            "consignee": doc.consignee_name or "",
            "pol": doc.port_of_loading or "",
            "pod": doc.port_of_discharge or "",
            "vessel": doc.vessel_name or "",
            "voyage": doc.voyage_no or "",
            "containers": containers,
        }

    def build_customs_pdf_data(self, doc_id: int) -> dict:
        """构建报关单 PDF 模板数据。"""
        from ..core.tenant import tenant_aware_query
        doc = tenant_aware_query(self.db, Document).filter(Document.id == doc_id).first()
        if not doc:
            raise ValueError(f"单证 {doc_id} 不存在")

        goods_list = []
        if doc.notes:
            try:
                notes_data = json.loads(doc.notes)
                goods_list = notes_data.get("goods_list", [])
            except (json.JSONDecodeError, TypeError):
                pass

        return {
            "ref_no": doc.doc_no,
            "date": doc.issue_date.isoformat() if doc.issue_date else date.today().isoformat(),
            "principal_name": doc.shipper_name or "",
            "broker_name": doc.customs_broker or "",
            "hs_code": doc.hs_code or "",
            "declared_value": doc.declared_value or 0,
            "trade_country": doc.trade_country or "",
            "goods": goods_list,
        }

    # ── 内部辅助方法 ───────────────────────────────

    def _get_customer_name(self, customer_id: Optional[int]) -> str:
        """根据客户ID获取客户名称。"""
        if not customer_id:
            return ""
        from ..models.customer import Customer
        customer = self.db.query(Customer).filter(Customer.id == customer_id).first()
        return customer.name if customer else ""
