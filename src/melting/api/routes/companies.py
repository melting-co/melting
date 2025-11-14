"""API routes for companies"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, Dict, Any
from melting.core.companies import get_company_manager

router = APIRouter(prefix="/api/companies", tags=["companies"])


class CreateCompanyRequest(BaseModel):
    name: str
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None


@router.get("/{company_id}")
async def get_company(company_id: str) -> Dict[str, Any]:
    """Get company by ID"""
    company_manager = get_company_manager()
    company = await company_manager.get_company(company_id)

    return {
        "status": "success",
        "data": company
    }


@router.post("/search")
async def search_companies(
    query: str = Query(..., min_length=1),
    limit: int = Query(100, ge=1, le=1000)
) -> Dict[str, Any]:
    """Search companies by name"""
    company_manager = get_company_manager()
    companies = await company_manager.search_companies(query, limit=limit)

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "count": len(companies)
        }
    }


@router.get("")
async def list_companies(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
) -> Dict[str, Any]:
    """List all companies with pagination"""
    company_manager = get_company_manager()
    companies = await company_manager.list_companies(limit=limit, offset=offset)

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "count": len(companies),
            "limit": limit,
            "offset": offset
        }
    }


@router.post("")
async def create_company(request: CreateCompanyRequest) -> Dict[str, Any]:
    """Create new company"""
    company_manager = get_company_manager()
    result = await company_manager.create_company(**request.model_dump())

    # Extract company from result (manager returns {'company': {...}, 'discovered_urls': ...})
    return {
        "status": "success",
        "message": "Company created successfully",
        "data": result["company"]
    }
