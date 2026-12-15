"""Built-in collaboration playbooks tuned for coding agents.

required_tags must match agent roles or capabilities (see dispatch_service._agent_labels):
pm / architect / developer / auditor / qa / ops / researcher / writer.
Icons are lucide keys rendered by the frontend; never emoji.
"""

_DELIVER = "交付时在回复里列出：改动文件清单、关键 diff 摘要、执行过的命令与结果。"


def _step(title: str, instruction: str, tag: str, review: str = "auto") -> dict:
    """Build one playbook step template."""
    return {"title": title, "instruction": instruction, "required_tags": [tag], "review_mode": review}


BUILTIN_PLAYBOOKS = (
    {
        "name": "需求→上线全流程",
        "description": "需求拆解、技术方案、编码实现、代码审查、发布上线五段式交付。",
        "icon": "rocket",
        "steps": [
            _step("需求拆解与验收标准", "把主题拆成用户场景、功能点与可验证的验收标准（Given/When/Then），"
                  "标出不做的范围与待主人确认的问题：{topic}", "pm"),
            _step("技术方案设计", "基于上游需求给出技术方案：涉及模块、接口/数据结构变更、兼容与迁移、"
                  "风险点与回滚方式，并拆出可独立提交的实现步骤：{topic}", "architect"),
            _step("编码实现与单测", "按上游方案实现并补齐单元测试，先读现有代码与约定再改，"
                  f"跑通测试与 lint 后再交付。{_DELIVER}主题：{{topic}}", "developer"),
            _step("代码审查与安全检查", "逐项复核上游改动：正确性、边界条件、错误处理、鉴权与注入风险、"
                  "测试覆盖；输出按严重级别排序的问题清单与修复建议：{topic}", "auditor"),
            _step("发布上线与回滚预案", "整理发布步骤、配置变更、数据备份与回滚命令，执行前向主人确认，"
                  "发布后给出健康检查结果：{topic}", "ops", "human"),
        ],
    },
    {
        "name": "研发→审计闭环",
        "description": "先实现自测，再由审计角色边界挑刺与安全验收。",
        "icon": "code",
        "steps": [
            _step("实现与自测", f"围绕主题完成实现并自测，补齐必要测试。{_DELIVER}主题：{{topic}}", "developer"),
            _step("边界挑刺与安全验收", "复核上游交付，挑刺边界与安全风险，给出可复现的问题与修复建议：{topic}",
                  "auditor"),
        ],
    },
    {
        "name": "Bug 修复闭环",
        "description": "复现定位根因，最小化修复并补回归测试，最后人工验收。",
        "icon": "bug",
        "steps": [
            _step("复现与根因定位", "先写出稳定复现步骤或失败用例，再沿调用链定位根因，"
                  "说明为什么会发生而不只是在哪里发生：{topic}", "developer"),
            _step("最小修复与回归测试", "针对根因做最小改动修复，补一条修复前失败、修复后通过的回归测试，"
                  f"确认未影响相邻功能。{_DELIVER}主题：{{topic}}", "developer"),
            _step("回归验收", "按复现步骤与回归测试核对修复效果，检查是否引入新问题：{topic}", "qa", "human"),
        ],
    },
    {
        "name": "PR 代码审查",
        "description": "审查出问题清单，开发按意见修复，审查方复核关闭。",
        "icon": "review",
        "steps": [
            _step("代码审查", "审查主题对应的改动：可读性、正确性、并发与资源释放、安全、测试，"
                  "输出 必须修复 / 建议优化 两级清单并附文件与行号：{topic}", "auditor"),
            _step("按意见修复", f"逐条处理上游审查意见，无法采纳的说明理由。{_DELIVER}主题：{{topic}}", "developer"),
            _step("复核关闭", "逐条核对修复结果，确认 必须修复 项全部关闭后给出结论：{topic}", "auditor"),
        ],
    },
    {
        "name": "重构与性能优化",
        "description": "先测基线，再重构实现，最后对比回归与性能数据。",
        "icon": "gauge",
        "steps": [
            _step("基线测量", "记录当前行为与性能基线（耗时、内存、查询次数等），补齐保护现有行为的测试：{topic}",
                  "developer"),
            _step("重构实现", f"在测试保护下分小步重构，保持对外行为不变。{_DELIVER}主题：{{topic}}", "developer"),
            _step("回归与性能对比", "对比重构前后测试结果与性能数据，给出结论与残留风险：{topic}", "qa", "human"),
        ],
    },
    {
        "name": "深度调研→结构化简报",
        "description": "先检索对比资料，再提炼结论与可发布简报。",
        "icon": "search",
        "steps": [
            _step("资料检索对比", "检索并对比多源资料，给出证据链与来源：{topic}", "researcher"),
            _step("提炼结论与发布稿", "基于上游资料提炼结论并撰写结构化简报：{topic}", "writer"),
        ],
    },
    {
        "name": "故障排查→运维复核",
        "description": "先定位根因与修复方案，再由人工验收复核。",
        "icon": "wrench",
        "steps": [
            _step("定位根因与方案", "结合日志、监控与最近变更定位故障根因，给出修复方案与影响面：{topic}", "ops"),
            _step("运维复核确认", "按清单复核修复效果并确认可回滚：{topic}", "ops", "human"),
        ],
    },
)
