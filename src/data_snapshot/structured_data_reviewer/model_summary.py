"""Present the saved statistical meaning without requiring the structured editor."""

import streamlit as st

from data_snapshot.structured_data_extraction.working_model import (
    Category,
    ModelEvidence,
    ModelReference,
    ModelScope,
    WorkingModel,
)

_STATUS = {
    "source_stated": "Source claim — check against the image",
    "interpretation": "Interpretation — needs confirmation",
    "user_supplied": "Provided by you",
    "unresolved": "Unknown — no value assumed",
    "not_applicable": "Not applicable",
}


def _label(category: Category) -> str:
    if category.display_label and category.display_label != category.source_label:
        return f"{category.display_label} (source: {category.source_label})"
    return category.source_label


def scope_label(model: WorkingModel, scope: ModelScope) -> str:
    """Describe the component, selected results and row restrictions in a scope.

    Parameters
    ----------
    model : WorkingModel
        Validated data model containing the referenced definitions.
    scope : ModelScope
        Component, result and category selection to explain.

    Returns
    -------
    str
        Human-readable scope, including both row and result restrictions.
    """
    component = next(c for c in model.components if c.id == scope.component_id)
    results = ", ".join(
        r.name
        for r in component.results
        if not scope.result_ids or r.id in scope.result_ids
    )
    selections = []
    for condition in scope.where:
        field = next(f for f in component.fields if f.id == condition.field_id)
        labels = ", ".join(
            _label(c) for c in field.categories if c.id in condition.category_ids
        )
        selections.append(f"{field.name}: {labels}")
    rows = "; and ".join(selections) if selections else "all rows"
    return f"{component.name} · {rows} · Results: {results}"


def _reference_label(model: WorkingModel, ref: ModelReference) -> str:
    component = next(c for c in model.components if c.id == ref.component_id)
    parts = [component.name]
    if ref.field_id:
        field = next(f for f in component.fields if f.id == ref.field_id)
        parts.append(field.name)
        if ref.category_id:
            parts.append(
                _label(next(c for c in field.categories if c.id == ref.category_id))
            )
    if ref.result_id:
        parts.append(next(r.name for r in component.results if r.id == ref.result_id))
    return " / ".join(parts)


def _evidence(items: list[ModelEvidence]) -> None:
    origins = {"image": "Image", "docling": "Docling", "user": "Your clarification"}
    for item in items:
        if item.text:
            st.text(item.text)
        st.caption(f"{origins[item.basis]} · {item.location}")


def render_model_summary(model: WorkingModel, *, show_decisions: bool = True) -> None:
    """Show all proposed meanings, scopes and open decisions without API calls.

    Parameters
    ----------
    model : WorkingModel
        Validated current draft. Rendering never edits or accepts the draft.
    show_decisions : bool, optional
        Include read-only decisions; false when the Q&A controller renders them.
    """
    st.subheader("What will be extracted")
    st.caption("Compare these proposed meanings and their scope with the image.")
    for component in model.components:
        with st.container(border=True):
            st.markdown(f"**{component.name}**")
            st.write(component.one_result_means)
            for field in component.fields:
                labels = ", ".join(_label(c) for c in field.categories)
                st.markdown(
                    f"**{field.name}:** {labels or 'Source text; categories are not fixed.'}"
                )
                st.caption(field.meaning)
                if field.source_label and field.source_label != field.name:
                    st.caption("Source heading: " + field.source_label)
            for result in component.results:
                kind = "Number" if result.value_type == "number" else "Text / category"
                st.markdown(f"**{result.name}** ({kind}) — {result.meaning}")
                if result.source_label and result.source_label != result.name:
                    st.caption("Source heading: " + result.source_label)
            if component.extraction_policy == "printed_only":
                st.info(
                    "Printed values only. Unlabelled bars or points will stay missing."
                )
            else:
                st.info(
                    "Printed values and image estimates. Estimates will be marked approximate."
                )
            contexts = [
                c
                for c in model.contexts
                if any(s.component_id == component.id for s in c.applies_to)
            ]
            for context in contexts:
                value = (
                    context.value
                    if context.value is not None
                    else (
                        "Not applicable"
                        if context.status == "not_applicable"
                        else "Unknown"
                    )
                )
                st.markdown(f"**{context.name}:** {value}")
                st.caption(_STATUS[context.status])
                st.write(context.meaning)
                for scope in context.applies_to:
                    if scope.component_id == component.id:
                        st.caption("Applies to: " + scope_label(model, scope))
            with st.expander("Source wording"):
                _evidence(component.evidence)
                for context in contexts:
                    if context.evidence:
                        st.markdown(f"**{context.name}**")
                        _evidence(context.evidence)

    if model.relationships:
        st.markdown("**Relationships and exclusions**")
        for relationship in model.relationships:
            st.write(relationship.description)
            st.caption(_STATUS[relationship.status])
            st.caption(
                _reference_label(model, relationship.from_ref)
                + " → "
                + _reference_label(model, relationship.to_ref)
            )
        with st.expander("Relationship evidence"):
            for relationship in model.relationships:
                st.write(relationship.description)
                _evidence(relationship.evidence)
    for question in model.questions:
        if question.resolution != "unresolved":
            st.markdown(f"**{question.question}**")
            st.write(question.answer)
            st.caption(
                "Provided by you"
                if question.resolution == "user"
                else "Source claim — check against the image"
            )
            for scope in question.applies_to:
                st.caption("Applies to: " + scope_label(model, scope))
            with st.expander("Answer evidence"):
                _evidence(question.evidence)

    if not show_decisions:
        return
    st.subheader("Review decisions")
    questions = [q for q in model.questions if q.resolution == "unresolved"]
    contexts = [
        c for c in model.contexts if c.status in {"interpretation", "unresolved"}
    ]
    relationships = [
        r for r in model.relationships if r.status in {"interpretation", "unresolved"}
    ]
    if not (questions or contexts or relationships):
        st.write(
            "No open questions or interpretations are flagged in this draft. Check the summary against the image before accepting."
        )
        return
    st.caption(
        "Unknown details can stay unknown. Use the revision request below if something needs changing."
    )
    for question in questions:
        with st.container(border=True):
            st.markdown(f"**{question.question}**")
            for scope in question.applies_to:
                st.caption("Applies to: " + scope_label(model, scope))
    for context in contexts:
        with st.container(border=True):
            st.markdown(f"**{context.name}**")
            st.write(context.value or context.meaning)
            st.caption(_STATUS[context.status])
            for scope in context.applies_to:
                st.caption("Applies to: " + scope_label(model, scope))
    for relationship in relationships:
        with st.container(border=True):
            st.write(relationship.description)
            st.caption(_STATUS[relationship.status])
            st.caption(
                _reference_label(model, relationship.from_ref)
                + " → "
                + _reference_label(model, relationship.to_ref)
            )
