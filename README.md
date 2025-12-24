# 智能旅游规划 Agent 

基于 **LangChain** + **LangGraph** + **Qwen (通义千问)** 构建的智能旅游规划系统。

该 Agent 采用 **Plan-and-Execute (规划-执行)** 架构，能够根据用户的一句模糊需求（如“去北京玩三天”），自主拆解任务、调用真实 API 查询天气与攻略、从攻略中提取热门景点、搜索真实景点照片，并最终生成一份图文并茂的 HTML 旅游行程单。

### 核心特性

- **🧠自主规划 (Planner)**: 将复杂需求拆解为“查天气”、“查攻略”、“订票”等子任务列表。
- **🔄 闭环执行 (Executor Loop)**: 具备任务校验机制，每完成一个步骤会将结果存入记忆（Context），并自动更新待办清单。
- **🌥️ 真实天气 (Amap/高德)**: 集成高德地图 API，提供精确到城市的未来天气预报。
- **🖼️ 智能配图 (Gallery Node)**: 在攻略生成后，自动分析文本提取核心景点（如“故宫”、“西湖”），并调用 Tavily 搜索真实图片，生成九宫格照片墙。
- **🎨 HTML 渲染**: 将所有结构化数据渲染为美观的、响应式的 HTML 报告。

### 系统架构 

本项目使用 LangGraph 构建了一个有向循环图：

WorkFlow

```mermaid
graph TD
    Start --> Planner
    Planner -->|生成任务列表| Executor
    Executor -->|调用工具| Tools
    Tools -->|返回结果| Verifier
    Verifier -->|任务完成?| Executor
    Verifier -->|列表清空?| Gallery
    Gallery -->|提取景点&搜图| Renderer
    Renderer -->|生成HTML| End
```

### 节点说明

1. **Planner**: 接收用户指令，生成初始任务清单（Plan）。
2. **Executor**: 从清单中取出第一个任务，决定调用哪个工具。
3. **Tools**: 包含高德天气、Tavily 搜索（攻略/图片）、模拟购票等工具。
4. **Verifier**: 检查工具执行结果，将其存入上下文（Context），并从清单中移除该任务。
5. **Gallery**: **(后处理节点)** 当所有规划任务完成后，分析上下文中的攻略文本，提取景点实体，批量搜索真实图片。
6. **Renderer**: 将 Context 中的天气、攻略、票务和图片墙组合成 HTML。

### 效果展示

Query：下周去北京玩3天，帮我查攻略和天气，并预定从武汉出发的票。

返回一个：[打开 travel_plan_gallery.html](./travel_plan_gallery.html)

![](images/1.png)