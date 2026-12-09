"""Expenses and CSV report API router."""

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.domain import Traveller
from app.schemas.schemas import ExpenseCreate, ExpenseOut, ExpenseReportOut
from app.services.auth_service import get_current_user
from app.services.expense_service import ExpenseService

router = APIRouter(prefix="/api/expenses", tags=["Expenses"])


@router.post("", response_model=ExpenseOut, status_code=201)
def add_expense(
    data: ExpenseCreate,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExpenseService(db).add_expense(current_user, data)


@router.get("/trip/{trip_id}", response_model=ExpenseReportOut)
def get_expense_report(
    trip_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = ExpenseService(db).get_report(trip_id, current_user)
    return ExpenseReportOut(
        trip_id=report["trip_id"],
        trip_budget=report["trip_budget"],
        total_planned=report["total_planned"],
        total_actual=report["total_actual"],
        budget_variance=report["budget_variance"],
        by_category=report["by_category"],
    )


@router.get("/trip/{trip_id}/csv", response_class=PlainTextResponse)
def export_expenses_csv(
    trip_id: int,
    current_user: Traveller = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    csv_text = ExpenseService(db).export_csv(trip_id, current_user)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="trip_{trip_id}_expenses.csv"'},
    )
