

import sys
import json
import os

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

try:
    from ai_repair_full_pipeline import run_pipeline_on_file
except Exception as e:
    print(json.dumps({"error": "IMPORT_ERROR", "detail": str(e)}))
    sys.exit(2)

def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No target file provided"}))
        sys.exit(1)

    target = sys.argv[1]
    tests = sys.argv[2] if len(sys.argv) > 2 else None

    try:
        
        result = run_pipeline_on_file(target, tests_file=tests)
        print(json.dumps(result))
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(json.dumps({"error": "RUNTIME_ERROR", "detail": str(e)}))
        sys.exit(3)

if __name__ == "__main__":
    main()
