"""ExpenseService for tracking planned vs actual expenses, budget variance, and CSV export."""

import csv
import io
from sqlalchemy.orm import Session

from app.models.domain import Expense, Traveller
from app.models.exceptions import AuthorizationError, NotFoundError
from app.repositories.repos import ExpenseRepository, TripRepository
from app.schemas.schemas import ExpenseCreate


class ExpenseService:
    """Manages trip expenses, category summaries, and CSV reporting."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = ExpenseRepository(db)
        self.trip_repo = TripRepository(db)

    def add_expense(self, user: Traveller, data: ExpenseCreate) -> Expense:
        trip = self.trip_repo.get_by_id(data.trip_id)
        if not trip:
            raise NotFoundError("Trip", data.trip_id)
        if trip.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to add expense to this trip")

        expense = Expense(
            trip_id=data.trip_id,
            traveller_id=user.traveller_id,
            category=data.category,
            description=data.description,
            planned_amount=data.planned_amount,
            actual_amount=data.actual_amount,
            expense_date=data.expense_date,
        )
        self.repo.save(expense)
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def get_report(self, trip_id: int, user: Traveller) -> dict:
        trip = self.trip_repo.get_by_id(trip_id)
        if not trip:
            raise NotFoundError("Trip", trip_id)
        if trip.traveller_id != user.traveller_id and user.role != "ADMIN":
            raise AuthorizationError("Not authorized to view this trip's expenses")

        expenses = self.repo.list_by_trip(trip_id)
        by_category: dict[str, dict[str, float]] = {}
        total_planned = 0.0
        total_actual = 0.0

        for exp in expenses:
            p = float(exp.planned_amount)
            a = float(exp.actual_amount)
            total_planned += p
            total_actual += a
            cat = by_category.setdefault(exp.category, {"planned": 0.0, "actual": 0.0, "variance": 0.0})
            cat["planned"] = round(cat["planned"] + p, 2)
            cat["actual"] = round(cat["actual"] + a, 2)
            cat["variance"] = round(cat["planned"] - cat["actual"], 2)

        return {
            "trip_id": trip_id,
            "trip_budget": float(trip.budget),
            "total_planned": round(total_planned, 2),
            "total_actual": round(total_actual, 2),
            "budget_variance": round(total_planned - total_actual, 2),
            "by_category": by_category,
            "expenses": expenses,
        }

    def export_csv(self, trip_id: int, user: Traveller) -> str:
        report = self.get_report(trip_id, user)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Expense ID", "Date", "Category", "Description", "Planned ($)", "Actual ($)", "Variance ($)"])
        for exp in report["expenses"]:
            p = float(exp.planned_amount)
            a = float(exp.actual_amount)
            writer.writerow([exp.expense_id, exp.expense_date.isoformat(), exp.category, exp.description, f"{p:.2f}", f"{a:.2f}", f"{(p - a):.2f}"])
        writer.writerow([])
        writer.writerow(["TOTAL", "", "", "", f"{report['total_planned']:.2f}", f"{report['total_actual']:.2f}", f"{report['budget_variance']:.2f}"])
        return output.getvalue()
