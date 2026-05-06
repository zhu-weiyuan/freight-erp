"""费用模板服务层。"""
from typing import List, Optional

from sqlalchemy.orm import Session

from ..models.charge_template import ChargeTemplate, ChargeCategory, ChargeUnit
from ..core.tenant import tenant_aware_query, inject_tenant_on_create


class ChargeTemplateService:
    """费用模板业务逻辑。"""

    def __init__(self, db: Session):
        self.db = db

    def list_templates(
        self,
        skip: int = 0,
        limit: int = 50,
        category: Optional[str] = None,
        invoice_type: Optional[str] = None,
        is_active: bool = True,
        keyword: Optional[str] = None,
    ) -> dict:
        """查询费用模板列表。"""
        query = tenant_aware_query(self.db, ChargeTemplate).filter(ChargeTemplate.is_active == is_active)

        if category:
            query = query.filter(ChargeTemplate.category == category)
        if invoice_type:
            query = query.filter(ChargeTemplate.invoice_type == invoice_type)
        if keyword:
            query = query.filter(
                ChargeTemplate.name.ilike(f"%{keyword}%") |
                ChargeTemplate.description.ilike(f"%{keyword}%")
            )

        total = query.count()
        items = query.order_by(ChargeTemplate.created_at.desc()).offset(skip).limit(limit).all()

        return {
            "total": total,
            "items": items,
        }

    def get_template(self, template_id: int) -> Optional[ChargeTemplate]:
        """获取单个模板。"""
        return tenant_aware_query(self.db, ChargeTemplate).filter(ChargeTemplate.id == template_id).first()

    def create_template(self, data: dict) -> ChargeTemplate:
        """创建费用模板。"""
        template = ChargeTemplate(**data)
        inject_tenant_on_create(template)
        self.db.add(template)
        self.db.commit()
        self.db.refresh(template)
        return template

    def update_template(self, template_id: int, data: dict) -> Optional[ChargeTemplate]:
        """更新费用模板。"""
        template = self.get_template(template_id)
        if not template:
            return None
        for key, value in data.items():
            if value is not None:
                setattr(template, key, value)
        self.db.commit()
        self.db.refresh(template)
        return template

    def delete_template(self, template_id: int) -> bool:
        """删除费用模板（软删除：设为非活跃）。"""
        template = self.get_template(template_id)
        if not template:
            return False
        template.is_active = False
        self.db.commit()
        return True

    def apply_templates(self, template_ids: List[int], quantity: float = 1) -> List[dict]:
        """根据模板批量生成发票行项目。

        Returns list of invoice line dicts ready to insert.
        """
        templates = (
            tenant_aware_query(self.db, ChargeTemplate)
            .filter(
                ChargeTemplate.id.in_(template_ids),
                ChargeTemplate.is_active == True,
            )
            .all()
        )

        lines = []
        for t in templates:
            if t.unit.value == "flat":
                amount = t.unit_price
            else:
                amount = t.unit_price * quantity

            unit_names = {
                "flat": "固定",
                "per_container": "每箱",
                "per_ton": "每吨",
                "per_cbm": "每立方米",
                "per_pkg": "每件",
            }

            lines.append({
                "description": f"{t.name} ({unit_names.get(t.unit.value, t.unit.value)})",
                "category": t.category.value if isinstance(t.category, ChargeCategory) else t.category,
                "quantity": quantity if t.unit.value != "flat" else 1,
                "unit_price": t.unit_price,
                "amount": round(amount, 2),
            })

        return lines

    def get_category_options(self) -> List[dict]:
        """获取费用分类选项（用于前端下拉框）。"""
        return [
            {"value": c.value, "label": self._category_label(c)}
            for c in ChargeCategory
        ]

    @staticmethod
    def _category_label(category: ChargeCategory) -> str:
        labels = {
            ChargeCategory.OCEAN_FREIGHT: "海运费",
            ChargeCategory.AIR_FREIGHT: "空运费",
            ChargeCategory.THC: "码头操作费(THC)",
            ChargeCategory.DOCUMENTATION: "文件费",
            ChargeCategory.CUSTOMS_CLEARANCE: "报关费",
            ChargeCategory.PICKUP_DELIVERY: "提送货费",
            ChargeCategory.INLAND_HAULAGE: "内陆运输",
            ChargeCategory.INSURANCE: "保险费",
            ChargeCategory.WAREHOUSE: "仓储费",
            ChargeCategory.CYL_SEAL: "封条费",
            ChargeCategory.VANNING: "装箱费",
            ChargeCategory.DEMANIFEST: "做箱费",
            ChargeCategory.AMENDMENT: "改单费",
            ChargeCategory.DEMURRAGE: "滞箱费",
            ChargeCategory.DETENTION: "滞港费",
            ChargeCategory.OTHER: "其他费用",
        }
        return labels.get(category, category.value)
