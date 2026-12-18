"""Source dataset shape. Additional attributes survive import and export."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, ValidationError, create_model

Iso = Annotated[StrictStr, Field(pattern=r'^\d{4}-\d{2}-\d{2}$')]
Amount = Annotated[StrictInt, Field(ge=0)]
CompanyId = Annotated[StrictStr, Field(pattern=r'^[A-Za-z0-9_-]{1,64}$')]


class Source(BaseModel):
    model_config = ConfigDict(extra='allow', strict=True)


class FinancialPeriod(Source):
    year: StrictInt = Field(ge=1, le=9999)
    available: Iso


class Exposure(Source):
    month: Iso
    bank: StrictStr = Field(min_length=1)
    balance: Amount
    limit: Amount
    overdue: Amount
    days: Amount
    secured: Amount
    unsecured: Amount
    guaranteed: Amount
    new_loan: Amount | None = None
    repayment: Amount | None = None
    opening_balance: Amount | None = None


class Trade(Source):
    contractor: CompanyId
    buyer: CompanyId


class TradeLink(Trade):
    is_related_company: StrictBool | None = None


class Sale(Trade):
    year: StrictInt = Field(ge=1, le=9999)
    quarter: StrictInt = Field(ge=1, le=4)
    filed: Iso
    supply: Amount
    vat: Amount
    total: Amount
    count: Amount


class Consent(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    effective_on: Iso
    company: StrictBool | None
    representative: StrictBool | None


class Profile(Source):
    corporate_no: StrictStr | None = None
    head_office_id: CompanyId | None = None
    business_no: StrictStr | None = None
    business_no_synthetic: StrictBool = False
    consent_history: list[Consent] = Field(default_factory=list)
    id: CompanyId
    name: StrictStr = Field(min_length=1)
    industry: StrictStr
    size: StrictStr
    role: Literal['계약자', '구매자']
    default: StrictBool
    deleted: StrictBool
    created: Iso


def dataset_schema(financial_groups):
    fields = {k: (StrictInt | None, None) for group in financial_groups for k in group}
    statement = create_model('Financial', __base__=FinancialPeriod, **fields)
    profile = create_model('Company', __base__=Profile, financials=(list[statement], ...),
                           loans=(list[Exposure], ...))
    return create_model('Dataset', __base__=Source, seed=(StrictInt, ...), as_of=(Iso, ...),
                        companies=(list[profile], ...), links=(list[TradeLink], ...), sales=(list[Sale], ...))


def check(model, raw):
    try:
        model.model_validate(raw)
    except ValidationError as error:
        first = error.errors(include_input=False)[0]
        raise ValueError('.'.join(map(str, first['loc'])) + ' — ' + first['msg']) from error
