"""Run with python -m examples.preflight from the repository root."""

import json

from grok_contract import GrokContractError, build_responses_payload


def main():
    for value in (0, 0.7, False):
        try:
            payload = build_responses_payload(
                "grok-4.7", "Explain backoff.", extra={"presence_penalty": value}
            )
        except GrokContractError as error:
            if "presence_penalty" not in str(error):
                raise
            result = "blocked: presence_penalty"
        else:
            result = json.dumps(payload, sort_keys=True)
        print(f"{json.dumps(value)} -> {result}")


if __name__ == "__main__":
    main()
