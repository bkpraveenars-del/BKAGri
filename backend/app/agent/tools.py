CLAUDE_TOOLS = [
    {
        "name": "classify_analysis_type",
        "description": "Classify uploaded breeding data to the appropriate statistical analysis pipeline",
        "input_schema": {
            "type": "object",
            "properties": {
                "analysis_type": {
                    "type": "string",
                    "enum": [
                        "field_trial", "rcbd", "gxe", "ttest", "chi_square", "posthoc",
                        "correlation_regression", "path_analysis", "d2_analysis", "dfa",
                        "line_tester", "diallel", "partial_diallel", "nc1", "nc2", "nc3",
                        "ttc", "gma", "ammi", "gge", "stability", "gwas",
                        "genomic_prediction", "pedigree",
                    ],
                    "description": "The most appropriate analysis type for this data",
                },
                "confidence": {
                    "type": "number",
                    "description": "Confidence 0.0-1.0",
                },
                "reasoning": {
                    "type": "string",
                    "description": "Brief justification",
                },
                "detected_traits": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "warnings": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["analysis_type", "confidence", "reasoning"],
        },
    },
    {
        "name": "request_clarification",
        "description": "When data is truly ambiguous, request clarification from the user",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "options": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["question", "options"],
        },
    },
]
