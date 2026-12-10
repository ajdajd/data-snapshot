"""Present the saved statistical meaning without requiring the structured editor."""

from data_snapshot.structured_data_extraction.working_model import (
    Category,
    ModelReference,
    ModelScope,
    WorkingModel,
)

_STATUS = {
    "interpretation": "Needs confirmation",
    "unresolved": "Unknown — no value assumed",
    "not_applicable": "Not applicable",
}


def _label(category: Category) -> str:
    if category.display_label and category.display_label != category.source_label:
        return f"{category.display_label} (source: {category.source_label})"
    return category.source_label


def scope_label(
    model: WorkingModel, scope: ModelScope, *, compact: bool = False
) -> str:
    """Describe the component, selected results and row restrictions in a scope.

    Parameters
    ----------
    model : WorkingModel
        Validated data model containing the referenced definitions.
    scope : ModelScope
        Component, result and category selection to explain.
    compact : bool, optional
        Format the scope for display within its component.

    Returns
    -------
    str
        Human-readable scope, including both row and result restrictions.
    """
    component = next(c for c in model.components if c.id == scope.component_id)
    result_names = [
        r.name
        for r in component.results
        if not scope.result_ids or r.id in scope.result_ids
    ]
    results = ", ".join(result_names)
    selections = []
    for condition in scope.where:
        field = next(f for f in component.fields if f.id == condition.field_id)
        labels = [_label(c) for c in field.categories if c.id in condition.category_ids]
        if compact:
            selections.append(f"{field.name} is {' or '.join(labels)}")
        else:
            selections.append(f"{field.name}: {', '.join(labels)}")
    if compact:
        rows = ", and ".join(selections) or "All rows"
        if len(result_names) == len(component.results):
            results = "All results"
        elif len(result_names) == 1:
            results = f"{results} only"
        return f"{rows} · {results}"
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


def model_changes(before: WorkingModel, after: WorkingModel) -> list[dict[str, str]]:
    """Compare individual review values by stable IDs, omitting internal citations."""
    labels = {
        "title": "Snapshot title",
        "components": "Parts of the image",
        "contexts": "Units, time and qualifications",
        "relationships": "Connections",
        "questions": "Review questions",
        "name": "Name",
        "one_result_means": "What one result means",
        "fields": "Groups",
        "results": "Values",
        "categories": "Categories",
        "meaning": "Meaning",
        "source_label": "Original label",
        "display_label": "Display label",
        "value_type": "Value type",
        "extraction_policy": "Extraction method",
        "kind": "Type",
        "value": "Value",
        "status": "Confirmation",
        "applies_to": "Applies to",
        "description": "Meaning",
        "from_ref": "Group or result",
        "to_ref": "Related group or result",
        "question": "Question",
        "answer": "Answer",
        "resolution": "Answer status",
    }
    wording = {
        "status": {
            "source_stated": "Specified",
            "user_supplied": "Specified",
            **_STATUS,
        },
        "resolution": {
            "unresolved": "Unresolved",
            "source": "Answered",
            "user": "Answered",
        },
        "extraction_policy": {
            "printed_only": "Copy written numbers only",
            "allow_estimates": "Allow approximate readings",
        },
        "value_type": {"number": "Number", "text": "Text / category"},
    }

    def values(model: WorkingModel) -> dict:
        rows = {}

        def walk(value, path: tuple, names: tuple) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key in {"id", "evidence"}:
                        continue
                    if key == "applies_to":
                        item = "\n".join(
                            scope_label(model, ModelScope.model_validate(scope))
                            for scope in item
                        )
                    elif key in {"from_ref", "to_ref"}:
                        item = _reference_label(
                            model, ModelReference.model_validate(item)
                        )
                    walk(item, (*path, key), (*names, labels[key]))
            elif isinstance(value, list):
                for index, item in enumerate(value, 1):
                    name = (
                        item.get("name")
                        or item.get("display_label")
                        or item.get("source_label")
                        or str(index)
                    )
                    walk(item, (*path, item["id"]), (*names, name))
            else:
                text = (
                    "Not specified"
                    if value is None
                    else wording.get(path[-1], {}).get(value, str(value))
                )
                rows[path] = (" · ".join(names), text)

        walk(model.model_dump(mode="json"), (), ())
        return rows

    old, new = values(before), values(after)
    changes = []
    for key in dict.fromkeys([*old, *new]):
        if key in old and key in new and old[key][1] == new[key][1]:
            continue
        changes.append(
            {
                "Changed item": (new.get(key) or old[key])[0],
                "Current draft": old[key][1] if key in old else "Not present",
                "Proposed revision": new[key][1] if key in new else "Removed",
            }
        )
    return changes


def render_model_summary(model: WorkingModel, *, show_decisions: bool = True) -> None:
    """Show all proposed meanings, scopes and open decisions without API calls.

    Parameters
    ----------
    model : WorkingModel
        Validated current draft. Rendering never edits or accepts the draft.
    show_decisions : bool, optional
        Include read-only decisions; false when the Q&A controller renders them.
    """
    import streamlit as st

    st.subheader("What will be extracted")
    st.caption("Compare these proposed meanings and their scope with the image.")
    for component in model.components:
        with st.container(border=True):
            st.markdown(f"#### {component.name}")
            st.write(component.one_result_means)
            for field in component.fields:
                labels = ", ".join(_label(c) for c in field.categories)
                st.markdown(
                    f"**{field.name}:** {labels or 'Source text; categories are not fixed.'}"
                )
            results = ", ".join(
                r.name + (" (text)" if r.value_type == "text" else "")
                for r in component.results
            )
            st.markdown("**Values:** " + results)
            if component.extraction_policy == "printed_only":
                st.markdown(
                    "**Extraction method:** Read the values as written in the image. Missing values stay blank."
                )
            else:
                st.markdown(
                    "**Extraction method:** Use written values and allow approximate readings from the image. Estimates will be marked approximate."
                )
            contexts = [
                c
                for c in model.contexts
                if any(s.component_id == component.id for s in c.applies_to)
            ]
            if contexts:
                st.markdown("**Units, time and qualifications**")
            for context in contexts:
                value = (
                    context.value
                    if context.value is not None
                    else _STATUS.get(context.status, "Unknown")
                )
                st.markdown(f"**{context.name}:** {value}")
                if context.status == "interpretation":
                    st.caption("Needs confirmation")
                for scope in context.applies_to:
                    if scope.component_id == component.id:
                        label = scope_label(model, scope).removeprefix(
                            component.name + " · "
                        )
                        st.caption("Applies to: " + label)
            with st.expander("What each part means"):
                if component.fields:
                    st.markdown("#### Groups and categories")
                for field in component.fields:
                    with st.container(border=True):
                        st.markdown(f"##### {field.name}")
                        st.markdown("**Meaning**")
                        st.text(field.meaning)
                st.markdown("#### Values to extract")
                for result in component.results:
                    with st.container(border=True):
                        st.markdown(f"##### {result.name}")
                        st.markdown("**Meaning**")
                        st.text(result.meaning)
                        kind = (
                            "Number"
                            if result.value_type == "number"
                            else "Text / category"
                        )
                        st.markdown("**Value type:** " + kind)
                if contexts:
                    st.markdown("#### Notes and qualifications")
                for context in contexts:
                    with st.container(border=True):
                        st.markdown(f"##### {context.name}")
                        st.markdown("**Meaning**")
                        st.text(context.meaning)

    if model.relationships:
        count = len(model.relationships)
        with st.expander(
            f"How the groups relate ({count} connection{'s' if count != 1 else ''})"
        ):
            st.write(
                "Check which groups or results are connected, and what each connection means."
            )
            for index, relationship in enumerate(model.relationships, 1):
                with st.container(border=True):
                    st.markdown(f"#### Connection {index}")
                    st.markdown("**Group or result**")
                    st.text(_reference_label(model, relationship.from_ref))
                    st.markdown("**Related group or result**")
                    st.text(_reference_label(model, relationship.to_ref))
                    st.markdown("**What this connection means**")
                    st.text(relationship.description)
                    if relationship.status in _STATUS:
                        st.caption(_STATUS[relationship.status])
    answered = [q for q in model.questions if q.resolution != "unresolved"]
    if answered:
        with st.expander(f"Recorded answers ({len(answered)})"):
            for question in answered:
                st.markdown(f"**{question.question}**")
                st.write(question.answer)
                for scope in question.applies_to:
                    st.caption("Applies to: " + scope_label(model, scope))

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
