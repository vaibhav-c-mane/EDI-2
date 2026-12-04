from datetime import date

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.report_service import EXPORTABLE, export_csv, report_summary

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    return report_summary(db)


@router.get("/datasets")
def datasets():
    return {"datasets": EXPORTABLE}


@router.get("/export/{dataset}")
def export(dataset: str, db: Session = Depends(get_db)):
    content = export_csv(db, dataset)
    filename = f"{dataset}_{date.today().isoformat()}.csv"
    return Response(content=content, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
