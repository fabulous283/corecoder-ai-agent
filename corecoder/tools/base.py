"""Base class for all tools."""

from abc import ABC, abstractmethod
from copy import deepcopy


class Tool(ABC):
    """Minimal tool interface. Subclass this to add new capabilities."""

    name: str
    description: str
    parameters: dict  # JSON Schema for the function args
    mutates_files: bool = False
    risk_level: str = "low"

    @abstractmethod
    def execute(self, **kwargs) -> str:
        """Run the tool and return a text result."""
        ...

    def schema(self) -> dict:
        """OpenAI function-calling schema."""
        parameters = deepcopy(self.parameters)
        if parameters.get("type") == "object":
            parameters.setdefault("additionalProperties", False)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": parameters,
            },
        }

    def validate_args(self, arguments: dict) -> str | None:
        """Return an error message if arguments do not match the tool schema."""
        if not isinstance(arguments, dict):
            return "arguments must be an object"
        schema = deepcopy(self.parameters)
        if schema.get("type") == "object":
            schema.setdefault("additionalProperties", False)
        try:
            from jsonschema import ValidationError, validate

            validate(instance=arguments, schema=schema)
            return None
        except ImportError:
            pass
        except ValidationError as e:
            return e.message

        properties = self.parameters.get("properties", {})
        required = self.parameters.get("required", [])
        missing = [name for name in required if name not in arguments]
        if missing:
            return f"missing required arguments: {', '.join(missing)}"
        extra = sorted(set(arguments) - set(properties))
        if extra:
            return f"unexpected arguments: {', '.join(extra)}"
        for name, value in arguments.items():
            expected = properties.get(name, {}).get("type")
            if expected == "string" and not isinstance(value, str):
                return f"{name} must be a string"
            if expected == "integer" and not isinstance(value, int):
                return f"{name} must be an integer"
            if expected == "boolean" and not isinstance(value, bool):
                return f"{name} must be a boolean"
        return None
