"""Field-level edits of an existing working model, validated by the backend."""

import json

from .model_summary import scope_label


def model_fields(model):
    groups = {}

    def add(group, path, label, value, *, options=(), optional=False, structured=False):
        groups.setdefault(group, []).append(
            {
                "name": "model:" + "/".join(map(str, path)),
                "path": path,
                "label": label,
                "value": (
                    json.dumps(value, ensure_ascii=False, indent=2)
                    if structured
                    else value
                ),
                "options": options,
                "optional": optional,
                "structured": structured,
            }
        )

    def add_evidence(group, key, evidence):
        add(
            group,
            (*key, "evidence"),
            "Supporting evidence (basis, text and location)",
            [item.model_dump() for item in evidence],
            structured=True,
        )

    add("Overview", ("title",), "Snapshot title", model.title)
    for index, component in enumerate(model.components):
        group = component.name
        key = ("components", index)
        add(group, (*key, "name"), "Component name", component.name)
        add(
            group,
            (*key, "one_result_means"),
            "What one result represents",
            component.one_result_means,
        )
        add(
            group,
            (*key, "extraction_policy"),
            "Extraction method",
            component.extraction_policy,
            options=(
                ("printed_only", "Copy written values only"),
                ("allow_estimates", "Also allow image estimates"),
            ),
        )
        for number, field in enumerate(component.fields):
            field_key = (*key, "fields", number)
            add(group, (*field_key, "name"), f"Field name ({field.id})", field.name)
            add(
                group,
                (*field_key, "meaning"),
                f"Meaning of {field.name}",
                field.meaning,
            )
            for ordinal, category in enumerate(field.categories):
                category_key = (*field_key, "categories", ordinal)
                add(
                    group,
                    (*category_key, "source_label"),
                    f"Source label ({category.id})",
                    category.source_label,
                )
                add(
                    group,
                    (*category_key, "display_label"),
                    f"Display label for {category.source_label}",
                    category.display_label,
                    optional=True,
                )
        for number, result in enumerate(component.results):
            result_key = (*key, "results", number)
            add(group, (*result_key, "name"), f"Result name ({result.id})", result.name)
            add(
                group,
                (*result_key, "meaning"),
                f"Meaning of {result.name}",
                result.meaning,
            )
            add(
                group,
                (*result_key, "value_type"),
                f"Value type for {result.name}",
                result.value_type,
                options=(("number", "Number"), ("text", "Text")),
            )
        add_evidence(group, key, component.evidence)
    for index, context in enumerate(model.contexts):
        group = f"Context · {context.name}"
        key = ("contexts", index)
        add(group, (*key, "value"), "Value or statement", context.value, optional=True)
        add(
            group,
            (*key, "status"),
            "How this is known",
            context.status,
            options=(
                ("source_stated", "Read from the image"),
                ("interpretation", "Inferred from source"),
                ("user_supplied", "Additional context from me"),
                ("unresolved", "Unknown"),
                ("not_applicable", "Not applicable"),
            ),
        )
        add(
            group,
            (*key, "applies_to"),
            "Scopes · "
            + "; ".join(scope_label(model, scope) for scope in context.applies_to),
            [scope.model_dump() for scope in context.applies_to],
            structured=True,
        )
        add_evidence(group, key, context.evidence)
    for index, relationship in enumerate(model.relationships):
        group = f"Relationship · {relationship.id}"
        key = ("relationships", index)
        add(
            group,
            (*key, "description"),
            "Relationship meaning",
            relationship.description,
        )
        add(
            group,
            (*key, "from_ref"),
            "This item",
            relationship.from_ref.model_dump(),
            structured=True,
        )
        add(
            group,
            (*key, "to_ref"),
            "Related item or parent",
            relationship.to_ref.model_dump(),
            structured=True,
        )
        add_evidence(group, key, relationship.evidence)
    for index, question in enumerate(model.questions):
        group = f"Question · {question.question}"
        key = ("questions", index)
        add(group, (*key, "answer"), "Answer", question.answer, optional=True)
        add(
            group,
            (*key, "resolution"),
            "Answer source",
            question.resolution,
            options=(
                ("unresolved", "Leave unresolved"),
                ("source", "Source image"),
                ("user", "Additional context from me"),
            ),
        )
        add_evidence(group, key, question.evidence)
    return groups


def apply_model_fields(model, form):
    data = model.model_dump(mode="json")
    for group in model_fields(model).values():
        for field in group:
            value = form.get(field["name"])
            if value is None:
                raise ValueError(f"The edit is missing a field: {field['label']}.")
            if field["structured"]:
                try:
                    value = json.loads(value)
                except ValueError as error:
                    raise ValueError(f"Use valid JSON for {field['label']}.") from error
            elif field["optional"] and not value.strip():
                value = None
            parent = data
            for key in field["path"][:-1]:
                parent = parent[key]
            parent[field["path"][-1]] = value
    for before, after in zip(model.contexts, data["contexts"]):
        if after["status"] in {"unresolved", "not_applicable"}:
            after["value"] = None
        elif (after["value"], after["status"]) != (
            before.value,
            before.status,
        ) and after["evidence"] == [item.model_dump() for item in before.evidence]:
            raise ValueError(f"Update the supporting evidence for {before.name}.")
    for question in data["questions"]:
        if question["resolution"] == "unresolved":
            question["answer"] = None
    return type(model).model_validate(data)
