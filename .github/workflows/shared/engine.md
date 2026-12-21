---
# engine:
#   id: claude
#   model: deepseek-v4-pro
#   env:
#     ANTHROPIC_BASE_URL: https://api.deepseek.com/anthropic
#     ANTHROPIC_API_KEY : ${{ secrets.DEEPSEEK_API_KEY  }}
engine:
  id: codex
  model: gpt-6-luna
  # 主模型上游返回 5xx/超时/模型不可用时，AWF 在同一进程内按顺序切换，不重启 agent
  fallback-models:
    - gpt-5.6-luna
    - gpt-5.6-sol
  env:
    OPENAI_BASE_URL: https://api.relaycore.cn
    OPENAI_API_KEY : ${{ secrets.PIXEL_API_KEY || secrets.OPENAI_API_KEY }}
---






