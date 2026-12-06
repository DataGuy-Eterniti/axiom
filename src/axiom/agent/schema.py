"""JSON schema for AXIOM repair proposals."""

REPAIR_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "diagnosis",
        "evidence_ids",
        "edits",
        "risks",
        "abstain",
    ],
    "properties": {
        "diagnosis": {
            "type": "string",
            "minLength": 1,
        },
        "evidence_ids": {
            "type": "array",
            "items": {
                "type": "string",
            },
            "uniqueItems": True,
        },
        "edits": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "path",
                    "original",
                    "replacement",
                ],
                "properties": {
                    "path": {
                        "type": "string",
                    },
                    "original": {
                        "type": "string",
                        "minLength": 1,
                    },
                    "replacement": {
                        "type": "string",
                    },
                },
            },
        },
        "risks": {
            "type": "array",
            "items": {
                "type": "string",
            },
        },
        "abstain": {
            "type": "boolean",
        },
    },
}
