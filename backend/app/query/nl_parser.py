import re
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple
from app.config import settings
from app.schemas.dataset import ColumnSchema
from app.schemas.query import (
    AggregationSpec,
    FilterCondition,
    NLDisambiguationOption,
    NLQueryParseResponse,
    SortSpec,
    StructuredQueryRequest,
)


class NLQueryProvider(ABC):
    """Extensible interface so an optional external LLM provider can be plugged in via env vars."""

    @abstractmethod
    def parse(
        self, dataset_id: str, prompt: str, schemas: List[ColumnSchema]
    ) -> NLQueryParseResponse:
        raise NotImplementedError


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _match_columns(prompt_norm: str, schemas: List[ColumnSchema]) -> List[Tuple[ColumnSchema, float]]:
    matches: List[Tuple[ColumnSchema, float]] = []
    prompt_tokens = set(prompt_norm.split())
    for s in schemas:
        col_norm = _normalize(s.original_name)
        if not col_norm:
            continue
        if re.search(rf"\b{re.escape(col_norm)}\b", prompt_norm):
            matches.append((s, 1.0))
            continue
        col_tokens = set(col_norm.split())
        overlap = col_tokens & prompt_tokens
        if overlap:
            score = len(overlap) / len(col_tokens)
            # Singular/plural tolerance
            if score >= 0.5:
                matches.append((s, score * 0.85))
                continue
        # Check singular/plural exact word match (e.g. "products" vs "product")
        for ct in col_tokens:
            for pt in prompt_tokens:
                if len(ct) >= 4 and (ct.rstrip("s") == pt.rstrip("s")):
                    matches.append((s, 0.7))
                    break
    # Deduplicate keeping highest score
    best: dict[str, Tuple[ColumnSchema, float]] = {}
    for s, sc in matches:
        if s.internal_id not in best or sc > best[s.internal_id][1]:
            best[s.internal_id] = (s, sc)
    return sorted(best.values(), key=lambda x: x[1], reverse=True)


class LocalRuleBasedNLProvider(NLQueryProvider):
    """Offline rule-based natural-language parser mapping English queries to StructuredQueryRequest."""

    AGG_PATTERNS = [
        (r"\b(total|sum)\b", "sum"),
        (r"\b(average|avg|mean)\b", "avg"),
        (r"\b(median)\b", "median"),
        (r"\b(minimum|min|lowest|smallest)\b", "min"),
        (r"\b(maximum|max|highest|largest)\b", "max"),
        (r"\b(count|how many|number of)\b", "count"),
    ]

    def parse(
        self, dataset_id: str, prompt: str, schemas: List[ColumnSchema]
    ) -> NLQueryParseResponse:
        prompt_clean = prompt.strip()
        prompt_norm = _normalize(prompt_clean)

        if not prompt_norm:
            return NLQueryParseResponse(
                understood=False,
                explanation="Enter a question referencing columns in your dataset.",
                unsupported_reason="Empty prompt.",
            )

        # Reject obviously unsupported predictive/external requests honestly
        if any(w in prompt_norm for w in ("predict", "forecast", "next year", "why did", "caus", "machine learning", "cluster")):
            return NLQueryParseResponse(
                understood=False,
                explanation="Predictive forecasting and causal explanations are not supported in the query parser.",
                unsupported_reason=(
                    "The local query parser translates filtering, grouping, ranking, and summary aggregations. "
                    "Use the Statistics tab for regression or trend inspection."
                ),
            )

        matched_cols = _match_columns(prompt_norm, schemas)
        numeric_cols = [s for s in schemas if s.effective_type == "numeric"]
        cat_cols = [s for s in schemas if s.effective_type in ("categorical", "boolean")]
        date_cols = [s for s in schemas if s.effective_type == "datetime"]

        # Detect top N
        top_match = re.search(r"\btop\s+(\d+)\b", prompt_norm)
        limit = int(top_match.group(1)) if top_match else 100
        limit = max(1, min(limit, 5000))

        # Detect aggregation intent
        detected_agg: Optional[str] = None
        for pat, agg_fn in self.AGG_PATTERNS:
            if re.search(pat, prompt_norm):
                detected_agg = agg_fn
                break

        # Detect trend over time ("monthly trend", "trend over time", "by month")
        if any(kw in prompt_norm for kw in ("monthly trend", "trend", "over time", "by month")):
            if not date_cols:
                return NLQueryParseResponse(
                    understood=False,
                    explanation="Cannot build a time trend because this dataset has no detected date/time column.",
                    unsupported_reason="No datetime column found in the active dataset.",
                )
            d_col = date_cols[0]
            matched_num = [s for s, _ in matched_cols if s.effective_type == "numeric"]
            if len(matched_num) == 0 and len(numeric_cols) > 1:
                return NLQueryParseResponse(
                    understood=False,
                    ambiguous=True,
                    confidence=0.5,
                    explanation=f'Detected a time trend request using "{d_col.original_name}", but multiple numeric metrics exist.',
                    clarification_prompt="Which numeric column should be tracked over time?",
                    options=[
                        NLDisambiguationOption(label=f"Sum of {c.original_name} by {d_col.original_name}", column_id=c.internal_id, operation="sum")
                        for c in numeric_cols[:6]
                    ],
                )
            metric = matched_num[0] if matched_num else (numeric_cols[0] if numeric_cols else None)
            if metric:
                req = StructuredQueryRequest(
                    dataset_id=dataset_id,
                    group_by=[d_col.internal_id],
                    aggregations=[AggregationSpec(column_id=metric.internal_id, func=detected_agg or "sum")],
                    sort_by=[SortSpec(column_id=d_col.internal_id, direction="asc")],
                    limit=limit,
                )
                return NLQueryParseResponse(
                    understood=True,
                    confidence=0.88,
                    explanation=f'Showing {detected_agg or "sum"} of "{metric.original_name}" grouped by "{d_col.original_name}".',
                    structured_query=req,
                )

        # Detect filter conditions: "where <col> is above/below/equals <val>"
        filters: List[FilterCondition] = []
        comp_patterns = [
            (r"\b(?:above|greater than|more than|over|>)\s+(-?\d+(?:\.\d+)?)", "gt"),
            (r"\b(?:at least|>=)\s+(-?\d+(?:\.\d+)?)", "gte"),
            (r"\b(?:below|less than|under|<)\s+(-?\d+(?:\.\d+)?)", "lt"),
            (r"\b(?:at most|<=)\s+(-?\d+(?:\.\d+)?)", "lte"),
            (r"\b(?:equals?|is|=)\s+([a-z0-9_.\-]+)", "eq"),
        ]
        for pat, op in comp_patterns:
            m = re.search(pat, prompt_norm)
            if m:
                raw_val = m.group(1)
                if op in ("gt", "gte", "lt", "lte"):
                    num_targets = [s for s, _ in matched_cols if s.effective_type == "numeric"]
                    if len(num_targets) == 1:
                        filters.append(FilterCondition(column_id=num_targets[0].internal_id, operator=op, value=float(raw_val)))
                    elif len(num_targets) == 0 and len(numeric_cols) == 1:
                        filters.append(FilterCondition(column_id=numeric_cols[0].internal_id, operator=op, value=float(raw_val)))
                    elif len(numeric_cols) > 1 and len(num_targets) == 0:
                        return NLQueryParseResponse(
                            understood=False,
                            ambiguous=True,
                            confidence=0.45,
                            explanation=f'Found comparison "{op} {raw_val}", but no numeric column name was matched.',
                            clarification_prompt=f"Which numeric column should be compared against {raw_val}?",
                            options=[
                                NLDisambiguationOption(label=c.original_name, column_id=c.internal_id, operation=op)
                                for c in numeric_cols[:6]
                            ],
                        )
                elif op == "eq" and matched_cols:
                    target_col = matched_cols[0][0]
                    if raw_val not in ("above", "below", "greater", "less", "missing"):
                        filters.append(FilterCondition(column_id=target_col.internal_id, operator="eq", value=raw_val))
                break

        # Detect "by <column>" grouping
        group_by: List[str] = []
        by_match = re.search(r"\bby\s+([a-z0-9\s]+)$", prompt_norm)
        if by_match:
            by_phrase = by_match.group(1).strip()
            by_cols = _match_columns(by_phrase, schemas)
            if by_cols:
                group_by.append(by_cols[0][0].internal_id)

        # Handle "top N <category>" when no explicit aggregation
        if top_match and not group_by and not filters:
            cat_matches = [s for s, _ in matched_cols if s.effective_type in ("categorical", "text", "boolean")]
            num_matches = [s for s, _ in matched_cols if s.effective_type == "numeric"]
            if cat_matches:
                g_col = cat_matches[0]
                if num_matches:
                    m_col = num_matches[0]
                    agg_fn = detected_agg or "sum"
                    alias = f"{agg_fn}_{m_col.internal_id}_0"
                    req = StructuredQueryRequest(
                        dataset_id=dataset_id,
                        group_by=[g_col.internal_id],
                        aggregations=[AggregationSpec(column_id=m_col.internal_id, func=agg_fn, alias=alias)],
                        sort_by=[SortSpec(column_id=alias, direction="desc")],
                        limit=limit,
                    )
                    return NLQueryParseResponse(
                        understood=True,
                        confidence=0.86,
                        explanation=f'Showing top {limit} "{g_col.original_name}" ranked by {agg_fn} of "{m_col.original_name}".',
                        structured_query=req,
                    )
                else:
                    # Rank by count if no numeric column specified
                    alias = f"count_{g_col.internal_id}_0"
                    req = StructuredQueryRequest(
                        dataset_id=dataset_id,
                        group_by=[g_col.internal_id],
                        aggregations=[AggregationSpec(column_id=g_col.internal_id, func="count", alias=alias)],
                        sort_by=[SortSpec(column_id=alias, direction="desc")],
                        limit=limit,
                    )
                    return NLQueryParseResponse(
                        understood=True,
                        confidence=0.84,
                        explanation=f'Showing top {limit} most frequent "{g_col.original_name}" values by record count.',
                        structured_query=req,
                    )

        # Handle aggregation + group_by ("total revenue by region")
        if detected_agg or group_by:
            metric_candidates = [
                s for s, _ in matched_cols if s.internal_id not in group_by and s.effective_type == "numeric"
            ]
            if detected_agg == "count" and not metric_candidates:
                target = schemas[0]
                aggs = [AggregationSpec(column_id=target.internal_id, func="count", alias=f"count_{target.internal_id}_0")]
            elif metric_candidates:
                m_col = metric_candidates[0]
                fn = detected_agg or "sum"
                aggs = [AggregationSpec(column_id=m_col.internal_id, func=fn, alias=f"{fn}_{m_col.internal_id}_0")]
            elif len(numeric_cols) == 1 and group_by:
                m_col = numeric_cols[0]
                fn = detected_agg or "sum"
                aggs = [AggregationSpec(column_id=m_col.internal_id, func=fn, alias=f"{fn}_{m_col.internal_id}_0")]
            elif group_by and len(numeric_cols) > 1:
                return NLQueryParseResponse(
                    understood=False,
                    ambiguous=True,
                    confidence=0.55,
                    explanation="Found grouping column, but the metric column is ambiguous.",
                    clarification_prompt="Which metric would you like to calculate?",
                    options=[
                        NLDisambiguationOption(
                            label=f'{detected_agg or "sum"} of {c.original_name}',
                            column_id=c.internal_id,
                            operation=detected_agg or "sum",
                        )
                        for c in numeric_cols[:6]
                    ],
                )
            else:
                return NLQueryParseResponse(
                    understood=False,
                    explanation="Could not identify a numeric column for that calculation.",
                    unsupported_reason="Mention an exact column name from your dataset (e.g., Revenue, Amount, GPA).",
                )

            sort_specs = []
            if aggs:
                sort_specs.append(SortSpec(column_id=aggs[0].alias or aggs[0].column_id, direction="desc"))

            req = StructuredQueryRequest(
                dataset_id=dataset_id,
                filters=filters,
                group_by=group_by,
                aggregations=aggs,
                sort_by=sort_specs,
                limit=limit,
            )
            return NLQueryParseResponse(
                understood=True,
                confidence=0.9,
                explanation="Mapped your request to an aggregated query.",
                structured_query=req,
            )

        # Pure filter query ("filter records where amount is above 5000")
        if filters:
            req = StructuredQueryRequest(
                dataset_id=dataset_id,
                filters=filters,
                limit=limit,
            )
            return NLQueryParseResponse(
                understood=True,
                confidence=0.88,
                explanation="Filtered dataset rows matching your condition.",
                structured_query=req,
            )

        # Matched columns without explicit operation -> show selected columns
        if matched_cols:
            cols = [s.internal_id for s, _ in matched_cols[:6]]
            req = StructuredQueryRequest(dataset_id=dataset_id, columns=cols, limit=limit)
            return NLQueryParseResponse(
                understood=True,
                confidence=0.72,
                explanation="Showing the columns referenced in your query.",
                structured_query=req,
            )

        return NLQueryParseResponse(
            understood=False,
            explanation="Could not match any column names or supported operations in your request.",
            unsupported_reason=(
                "Try referencing exact column names with operations like 'total <metric> by <category>', "
                "'top 10 <category>', 'where <column> is above <value>', or 'monthly trend'."
            ),
        )


def get_nl_provider() -> NLQueryProvider:
    if settings.llm_provider and settings.llm_provider.lower() != "none" and settings.llm_api_key:
        # Placeholder hook for future external LLM provider when explicitly configured via env vars.
        return LocalRuleBasedNLProvider()
    return LocalRuleBasedNLProvider()
