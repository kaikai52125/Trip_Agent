import os
import json
import random
import requests
from typing import List, Dict, Annotated, TypedDict, Union

# LangChain / LangGraph 核心组件
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage, BaseMessage
from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_community.tools.tavily_search import TavilySearchResults
from tavily import TavilyClient
# --- 配置 ---

TAVILY_API_KEY = "XXX"
AMAP_KEY = "XXX"
tavily_client = TavilyClient(api_key=TAVILY_API_KEY)
if not os.getenv("DASHSCOPE_API_KEY"):
    print("Warning: 请设置 DASHSCOPE_API_KEY 环境变量")

llm = ChatOpenAI(
    api_key="XXX",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    model="qwen-plus",
    temperature=0.1
)


# --- 2. 定义工具 (Tools) ---
@tool
def get_weather(city_name: str):
    """
    使用高德地图API查询中国城市的未来天气预报。
    输入：城市中文名称（如：北京市、三亚市、杭州市）。
    """
    # ... (代码保持不变) ...
    print(f"🌤️ [Amap Weather] 正在查询: {city_name}")
    if not AMAP_KEY or "你的" in AMAP_KEY:
        return "错误：请先设置高德地图 API Key。"
    try:
        geo_url = f"https://restapi.amap.com/v3/config/district?keywords={city_name}&subdistrict=0&key={AMAP_KEY}"
        geo_res = requests.get(geo_url).json()
        if not geo_res.get('districts'):
            return f"未找到城市：{city_name}"
        adcode = geo_res['districts'][0]['adcode']
        weather_url = f"https://restapi.amap.com/v3/weather/weatherInfo?city={adcode}&extensions=all&key={AMAP_KEY}"
        weather_res = requests.get(weather_url).json()
        if weather_res['status'] == '1' and weather_res['forecasts']:
            forecast = weather_res['forecasts'][0]
            report = f"【{forecast['city']}未来天气预报】\n"
            for cast in forecast['casts']:
                report += f"- {cast['date']} (周{cast['week']}): {cast['dayweather']}/{cast['nightweather']}, {cast['nighttemp']}~{cast['daytemp']}°C\n"
            return report
        return "获取天气数据失败。"
    except Exception as e:
        return f"接口调用出错: {str(e)}"


@tool
def search_info(query: str):
    """
    联网搜索真实信息。用于查询天气、景点介绍、攻略等。
    """
    print(f"🔎 [Tavily Search] 正在搜索: {query}")
    try:
        search = TavilySearchResults(max_results=3)
        results = search.invoke(query)
        content = ""
        for res in results:
            content += f"- {res['content']}\n"
        return content
    except Exception as e:
        return f"搜索工具暂时不可用: {str(e)}"


@tool
def image_search(keyword: str):
    """
    使用 Tavily 搜索真实的图片 URL。
    """
    print(f"🖼️ [Tavily Image] 正在搜图: {keyword}")
    try:
        # 使用 Tavily 原生客户端的 include_images 参数
        response = tavily_client.search(keyword, search_depth="basic", include_images=True, max_results=1)

        images = response.get("images", [])

        if images:
            # 返回第一张图片的 URL
            print(images[0])
            return images[0]
        else:
            print(f"⚠️ 未找到 '{keyword}' 的图片，使用备用图。")
            # 备用：如果搜不到，使用静态占位符，避免页面挂掉
            return "https://via.placeholder.com/800x600?text=No+Image"

    except Exception as e:
        print(f"❌ 搜图异常: {e}")
        return "https://via.placeholder.com/800x600?text=Error"


@tool
def book_ticket_mock(origin: str, destination: str, date: str, transport_type: str = "flight"):
    """
    预订机票或火车票 (Mock)。
    """
    # ... (代码保持不变) ...
    print(f"🎫 [Mock Booking] 正在尝试预订: {origin} -> {destination}")
    return json.dumps({
        "status": "success",
        "ticket_id": f"TKT-{random.randint(10000, 99999)}",
        "price": random.randint(400, 2500),
        "departure_time": "10:00",
        "arrival_time": "14:00"
    })


tools = [book_ticket_mock, search_info, image_search]
llm_with_tools = llm.bind_tools(tools)


# --- 3. 状态管理 ---
class AgentState(TypedDict):
    user_request: str
    plan: List[str]
    context: Dict
    messages: Annotated[List[BaseMessage], add_messages]
    final_html: str


# --- 4. 节点逻辑 (Nodes) ---

def planner_node(state: AgentState):
    """规划师：分解任务"""
    request = state["user_request"]
    print(f"\n🧠 [Planner] 正在拆解需求: {request}")

    # 【修改点 1】: 修改 Prompt，删除原本强制要求的 'image_search'
    # 告诉 Planner 不要管图片，图片由后续节点自动处理
    prompt = f"""
    你是一个智能旅游助手。用户想："{request}"。
    请生成一个**简洁**的 Python 字符串列表，代表执行步骤。

    规则：
    1. 必须包含 'get_weather': 查准确的天气预报.
    2. 必须包含 'search_info' 来获取详细的旅游攻略。
    3. 必须包含 'book_ticket_mock' 来预定交通。
    4. **不需要**包含“搜索图片”的步骤，系统会在最后自动根据攻略配图。
    5. 步骤描述要清晰。

    返回示例：
    ["查询武汉的最近几天的天气", "查询武汉的三日游攻略", "预定北京到上海的机票"]
    """
    response = llm.invoke(prompt)

    content = response.content.strip()
    try:
        start = content.find("[")
        end = content.rfind("]") + 1
        plan = eval(content[start:end])
    except:
        plan = ["查询目的地天气", "查询旅游攻略", "预定交通票务"]

    return {"plan": plan, "context": {}}


def executor_node(state: AgentState):
    """执行者：处理 Plan 中的第一个任务"""
    # ... (代码保持不变) ...
    plan = state["plan"]
    current_task = plan[0]
    context = state["context"]

    system_prompt = f"""
    你是一个执行 Agent。
    当前目标: {current_task}
    已获取的信息: {json.dumps(context, ensure_ascii=False, indent=2)}
    请调用工具完成目标。
    """
    response = llm_with_tools.invoke([SystemMessage(content=system_prompt)])
    return {"messages": [response]}


from langgraph.prebuilt import ToolNode

tool_node = ToolNode(tools)


def verifier_node(state: AgentState):
    """校验者：检查结果并更新 Plan"""

    messages = state["messages"]
    last_msg = messages[-1]
    current_plan = state["plan"]
    context = state["context"]

    if last_msg.type == "tool":
        tool_result = last_msg.content
        current_task = current_plan[0]
        print(f"✅ [Verifier] 任务 '{current_task}' 完成。")
        context[current_task] = tool_result
        return {"plan": current_plan[1:], "context": context}

    elif last_msg.type == "ai" and not last_msg.tool_calls:
        context[current_plan[0]] = last_msg.content
        return {"plan": current_plan[1:], "context": context}

    return {}


# 【修改点 2】: 新增 Gallery Node (相册生成器)
def gallery_node(state: AgentState):
    """
    相册生成器：分析 Context 中的攻略，提取景点，并搜索真实图片。
    """
    print(f"\n🖼️ [Gallery] 正在分析攻略并提取景点...")
    context = state["context"]

    # 1. 把所有查到的文本拼接起来给 LLM 分析
    all_context_text = json.dumps(context, ensure_ascii=False)

    # 2. 让 LLM 提取景点
    extract_prompt = f"""
    根据以下旅游信息，提取出 3-6 个最核心的景点名称。

    信息内容:
    {all_context_text}

    要求：
    - 只返回一个 Python 字符串列表。
    - 不要包含任何解释。
    - 例如: ["故宫", "天坛", "长城"]
    """

    try:
        response = llm.invoke(extract_prompt)
        attractions = eval(response.content.strip())
        if not isinstance(attractions, list):
            attractions = []
    except:
        print("提取景点失败，使用默认值")
        attractions = []

    print(f"📍 提取到的景点: {attractions}")

    # 3. 循环调用 image_search 工具
    images_html = ""
    if attractions:
        images_html = '<div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 20px;">'
        for att in attractions:
            # 直接调用 image_search 工具逻辑
            # 注意：在 LangGraph 节点里，可以直接调用 tool 的 invoke
            try:
                img_url = image_search.invoke(att)
                images_html += f'''
                <div style="text-align: center;">
                    <img src="{img_url}" style="width:100%; height:150px; object-fit:cover; border-radius:8px;">
                    <p style="font-size:12px; color:#666;">{att}</p>
                </div>
                '''
            except Exception as e:
                print(f"搜图失败: {att}")
        images_html += '</div>'

    # 4. 将生成的 HTML 片段存入 Context，专门给 Renderer 用
    context["generated_gallery_html"] = images_html
    return {"context": context}


def renderer_node(state: AgentState):
    """渲染者：生成 HTML"""
    print("\n🎨 [Renderer] 正在生成报告...")
    context = state["context"]
    request = state["user_request"]

    # 【修改点 3】: Prompt 中明确提及刚刚生成的 gallery
    prompt = f"""
    你是前端工程师。根据以下数据生成一个完整的 HTML 旅游行程页面。

    用户需求: {request}
    数据(JSON): {json.dumps(context, ensure_ascii=False)}

    要求：
    1. 使用卡片式布局，美观大方。
    2. **必须将数据中 'generated_gallery_html' 字段包含的 HTML 代码原封不动地插入到页面中** (通常放在行程介绍之后)。
    3. 清晰展示天气、交通和攻略文字。
    4. 不要使用 Markdown，直接返回 HTML 代码。
    """
    response = llm.invoke(prompt)
    return {"final_html": response.content}


# --- 5. 构建图 (Graph) ---

workflow = StateGraph(AgentState)

workflow.add_node("planner", planner_node)
workflow.add_node("executor", executor_node)
workflow.add_node("tools", tool_node)
workflow.add_node("verifier", verifier_node)
# 添加新节点
workflow.add_node("gallery", gallery_node)
workflow.add_node("renderer", renderer_node)

workflow.add_edge(START, "planner")
workflow.add_edge("planner", "executor")


def should_continue(state: AgentState):
    last_message = state["messages"][-1]
    if last_message.tool_calls:
        return "tools"
    return "verifier"


workflow.add_conditional_edges("executor", should_continue)
workflow.add_edge("tools", "verifier")


# 【修改点 4】: 修改 Verifier 后的流向
# 原来：如果计划空了 -> Renderer
# 现在：如果计划空了 -> Gallery (先去配图) -> Renderer
def check_plan(state: AgentState):
    if len(state["plan"]) > 0:
        return "executor"  # 还有任务，继续干活
    return "gallery"  # 任务干完了，去生成图片墙


workflow.add_conditional_edges("verifier", check_plan)

# Gallery 做完后去 Renderer
workflow.add_edge("gallery", "renderer")
workflow.add_edge("renderer", END)

app = workflow.compile()

# --- 6. 运行 ---

if __name__ == "__main__":
    user_input = "下周去北京玩3天，帮我查攻略和天气，并预定从武汉出发的票。"

    print(f"🚀 启动 Agent...\n需求: {user_input}")

    inputs = {"user_request": user_input, "plan": [], "context": {}, "messages": []}

    final_state = None
    for event in app.stream(inputs):
        for key, value in event.items():
            if key == "renderer":
                final_state = value

    if final_state and "final_html" in final_state:
        html_content = final_state["final_html"].replace("```html", "").replace("```", "")
        filename = "travel_plan_gallery.html"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(html_content)

        print(f"\n✨ 完成！HTML 已生成: {filename}")
        print("Agent 已根据搜索到的攻略，自动提取景点并生成了九宫格图片。")