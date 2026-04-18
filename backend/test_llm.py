from src.agents.langgraph_runner import run_langgraph_demo
import logging
import json

logging.basicConfig(level=logging.ERROR)

print("Running demo with qwen2.5:1.5b...")
try:
    res = run_langgraph_demo("Automate a new B2B client onboarding for a high-usage AI software contract, ensuring that the usage-based limits are set correctly in the CRM and that legal Redlines trigger human review. Summarize what a growth agent should check before creating a Salesforce lead for a B2B SaaS prospect.")
    print("\n\n==== FINAL OUTPUT ====\n")
    print(json.dumps(res, indent=2))
except Exception:
    import traceback
    traceback.print_exc()
