from __future__ import annotations

import json
import time

from fund_pipeline.scheduler import _pipeline, run_pending_data_acquisition


def main() -> None:
    _pipeline().repository.recover_interrupted_data_acquisition()
    while True:
        result = run_pending_data_acquisition()
        if result is not None:
            print(
                json.dumps(
                    {"job": "data-acquisition", "result": result},
                    ensure_ascii=False,
                    default=str,
                ),
                flush=True,
            )
        time.sleep(5 if result is not None else 10)


if __name__ == "__main__":
    main()
