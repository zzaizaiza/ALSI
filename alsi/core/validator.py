"""
Consistency Validator — 媒体一致性预检模块 (Branch-02)

⚠️ 此为 Branch-02 存根，预留接口待后续开发。
"""

from __future__ import annotations

from ..agent import TaskContext, ALSIAgent


class ConsistencyValidator:
    """媒体一致性校验器 (存根)"""

    def __init__(self, agent: ALSIAgent):
        self._agent = agent

    async def validate(self, ctx: TaskContext) -> dict:
        """执行一致性校验 (待实现)"""
        return {
            "status": "stub",
            "conflicts": [],
            "summary": "Validator not yet implemented (Branch-02)",
        }
