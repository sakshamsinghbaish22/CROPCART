from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_optional_user, require_roles
from app.db.session import get_db
from app.models.ai import QualityAssessment
from app.models.user import FarmerProfile, User
from app.schemas.ai import AssistantQueryRequest, FarmerMatchRequest, GradeConfirmRequest, PricingRequest
from app.services.ai.assistant_service import answer_assistant_query
from app.services.ai.demand_service import generate_demand_insights
from app.services.ai.matching_service import recommend_farmers_for_buyer
from app.services.ai.pricing_service import compute_smart_pricing
from app.services.ai.quality_service import analyze_produce_image
from app.services.storage import get_storage_backend, save_validated_upload

router = APIRouter(prefix="/ai", tags=["AI Services"])


@router.post("/quality-assess")
async def assess_produce_quality(
    crop_type: str = Form(...),
    product_id: Optional[int] = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id))
    if not fp:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Farmer profile required.")

    stored = await save_validated_upload(file, scope="public", folder="quality", allow_pdf=False)
    image_bytes = get_storage_backend().read_bytes(stored.storage_key)

    result = analyze_produce_image(image_bytes, crop_type)

    record = QualityAssessment(
        product_id=product_id,
        farmer_id=fp.id,
        crop_type=result.crop_label,
        image_url=stored.public_url or "",
        storage_key=stored.storage_key,
        suggested_grade=result.suggested_grade,
        visual_observations=result.visual_observations,
        detected_defects=result.detected_defects,
        confidence_score=result.confidence_score,
        model_version=result.model_version,
        assessment_mode=result.assessment_mode,
        disclaimer=result.disclaimer,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "id": record.id,
        "crop_type": record.crop_type,
        "image_url": record.image_url,
        "suggested_grade": record.suggested_grade,
        "farmer_confirmed_grade": record.farmer_confirmed_grade,
        "visual_observations": record.visual_observations,
        "detected_defects": record.detected_defects,
        "confidence_score": float(record.confidence_score) if record.confidence_score else None,
        "model_version": record.model_version,
        "assessment_mode": record.assessment_mode,
        "disclaimer": record.disclaimer,
        "assessed_at": record.assessed_at.isoformat(),
    }


@router.patch("/quality-assess/{assessment_id}/confirm")
def confirm_quality_grade(
    assessment_id: int,
    payload: GradeConfirmRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id))
    qa = db.get(QualityAssessment, assessment_id)
    if not qa or not fp or qa.farmer_id != fp.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quality assessment not found.")
    qa.farmer_confirmed_grade = payload.farmer_confirmed_grade
    db.commit()
    return {"id": qa.id, "farmer_confirmed_grade": qa.farmer_confirmed_grade}


@router.post("/pricing/recommend")
def get_pricing_recommendation(
    payload: PricingRequest,
    current_user: User = Depends(require_roles("farmer", "admin")),
    db: Session = Depends(get_db),
):
    fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id))
    out = compute_smart_pricing(
        db,
        crop_name=payload.crop_name,
        variety=payload.variety,
        grade=payload.grade,
        unit=payload.unit,
        quantity=payload.quantity,
        district=payload.district or (fp.district if fp else None),
        state=payload.state or (fp.state if fp else None),
        farmer_id=fp.id if fp else None,
        product_id=payload.product_id,
        persist=True,
    )
    db.commit()
    return {
        "crop_name": out.crop_name,
        "grade": out.grade,
        "unit": out.unit,
        "suggested_min_price": float(out.suggested_min_price),
        "suggested_regular_price": float(out.suggested_regular_price),
        "suggested_premium_price": float(out.suggested_premium_price),
        "reasoning": out.reasoning,
        "data_source": out.data_source,
        "data_freshness": out.data_freshness,
        "reliability_indicator": out.reliability_indicator,
        "sample_count": out.sample_count,
    }


@router.get("/demand/insights")
def get_demand_insights(
    current_user: User = Depends(require_roles("farmer", "admin")),
    db: Session = Depends(get_db),
):
    fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id)) if current_user.role == "farmer" else None
    return generate_demand_insights(db, farmer_id=fp.id if fp else None)


@router.post("/matching/recommend")
def get_farmer_matches(
    payload: FarmerMatchRequest,
    db: Session = Depends(get_db),
):
    return recommend_farmers_for_buyer(
        db,
        crop_query=payload.crop_query,
        buyer_pincode=payload.pincode,
        preferred_grade=payload.preferred_grade,
        max_price=payload.max_price,
        limit=payload.limit,
    )


@router.post("/assistant/query")
def query_cropcart_assistant(
    payload: AssistantQueryRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return answer_assistant_query(
        db,
        user=current_user,
        query=payload.query,
        pincode=payload.pincode,
    )
