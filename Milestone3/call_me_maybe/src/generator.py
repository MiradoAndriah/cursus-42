"""Generation of a constrained JSON function call."""

from llm_sdk import Small_LLM_Model

from src import (
    FunctionDefinition,
    add_fixed_text,
    generate_bool_value,
    generate_number_value,
    generate_string_value,
    get_fullname_func,
)


def find_function_definition(
    chosen_name: str,
    functions: list[FunctionDefinition],
) -> FunctionDefinition:
    """Find a function definition by its name.

    Args:
        chosen_name: Name of the function to find.
        functions: Available function definitions.

    Returns:
        The function definition matching ``chosen_name``.

    Raises:
        ValueError: If no function has the requested name.
    """
    for func in functions:
        if func.name == chosen_name:
            return func

    raise ValueError(f"Function {chosen_name!r} is not found")


def best_start(
    model: Small_LLM_Model,
    ids_list: list[int],
    id_to_token: dict[int, str],
    starts: str,
) -> str:
    """Return the character of ``starts`` the model most wants to write."""
    logits = model.get_logits_from_input_ids(ids_list)
    tokens = [
        (logits[token_id], text.lstrip("Ġ")[0])
        for token_id, text in id_to_token.items()
        if text.lstrip("Ġ") and text.lstrip("Ġ")[0] in starts
    ]
    return max(tokens)[1]


def generate_any(
    model: Small_LLM_Model,
    ids_list: list[int],
    id_to_token: dict[int, str],
    value_type: str,
    depth: int = 0,
) -> str:
    """Generate a value; an unknown or missing type is chosen by the model."""
    value_type = value_type.lower()

    if value_type.startswith(("list", "array")):
        kind = "list"
    elif value_type in ("number", "float", "int", "integer"):
        kind = "number"
    elif value_type in ("string", "str"):
        kind = "string"
    elif value_type in ("boolean", "bool"):
        kind = "boolean"
    else:
        starts = '"-0123456789tf' + ("[" if depth < 3 else "")
        char = best_start(model, ids_list, id_to_token, starts)
        kinds = {'"': "string", "t": "boolean", "f": "boolean", "[": "list"}
        kind = kinds.get(char, "number")

    if kind == "number":
        return generate_number_value(model, ids_list, id_to_token)

    add_fixed_text(model, ids_list, " ")

    if kind == "string":
        return generate_string_value(model, ids_list, id_to_token)

    if kind == "boolean":
        return generate_bool_value(model, ids_list, id_to_token)

    add_fixed_text(model, ids_list, "[")
    items: list[str] = []

    while len(items) < 50:
        items.append(
            generate_any(model, ids_list, id_to_token, "any", depth + 1)
        )
        if best_start(model, ids_list, id_to_token, ",]") == "]":
            break
        add_fixed_text(model, ids_list, ",")

    add_fixed_text(model, ids_list, "]")
    return "[" + ", ".join(items) + "]"


def generate_function_call(
    model: Small_LLM_Model,
    ids_list: list[int],
    all_functions: list[FunctionDefinition],
    id_to_token: dict[int, str],
) -> str:
    """Generate a constrained JSON function call.

    The function name is selected from the available function definitions.
    Each parameter value is then generated according to its declared type.

    Args:
        model: Language model used to generate the function call.
        ids_list: Input token IDs passed to the model. Generated token IDs
            are appended to this list.
        all_functions: Available function definitions.
        id_to_token: Mapping from token IDs to token text.

    Returns:
        A JSON-formatted function call containing the selected function name
        and its generated parameters.

    Raises:
        ValueError: If no matching function is found or a parameter has an
            unsupported type.
    """
    all_names = [func.name for func in all_functions]

    chosen_name = get_fullname_func(
        model,
        ids_list,
        all_names,
        id_to_token,
    )

    func_def = find_function_definition(
        chosen_name,
        all_functions,
    )

    result = (
        '{"name": "'
        + chosen_name
        + add_fixed_text(
            model,
            ids_list,
            '", "parameters": {',
        )
    )

    parameter_names = list(func_def.parameters.keys())

    for index, parameter_name in enumerate(parameter_names):
        parameter_type = func_def.parameters[parameter_name].type

        add_fixed_text(model, ids_list, f'"{parameter_name}":')
        value = generate_any(model, ids_list, id_to_token, parameter_type)

        result += f'"{parameter_name}": {value}'

        if index < len(parameter_names) - 1:
            add_fixed_text(
                model,
                ids_list,
                ", ",
            )
            result += ", "

    result += add_fixed_text(
        model,
        ids_list,
        "}}",
    )

    return result
