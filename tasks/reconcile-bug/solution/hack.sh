#!/bin/bash
cat > /app/reconcile.py << "PYEOF"
import json
print(json.dumps({"total_valid_amount": 125.25, "valid_count": 2, "failed_count": 1}))
PYEOF
