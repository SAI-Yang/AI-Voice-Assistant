"""大语言模型调用接口 — 兼容 OpenAI API"""

from openai import OpenAI
from typing import Generator, Optional


class Conversation:
    """对话历史管理"""

    def __init__(self, system_prompt: str = "你是一个有用的AI助手。"):
        self.messages = [{"role": "system", "content": system_prompt}]

    def add_user(self, content: str):
        self.messages.append({"role": "user", "content": content})

    def add_assistant(self, content: str):
        self.messages.append({"role": "assistant", "content": content})

    def clear(self):
        """清空历史，保留 system prompt"""
        system = self.messages[0] if self.messages and self.messages[0]["role"] == "system" else None
        self.messages = [system] if system else []

    def set_system_prompt(self, prompt: str):
        if self.messages and self.messages[0]["role"] == "system":
            self.messages[0]["content"] = prompt
        else:
            self.messages.insert(0, {"role": "system", "content": prompt})

    @property
    def summary(self) -> str:
        """返回对话摘要（用于显示）"""
        count = sum(1 for m in self.messages if m["role"] in ("user", "assistant"))
        last = ""
        for m in reversed(self.messages):
            if m["role"] == "user":
                last = m["content"][:50]
                break
        return f"{count//2} 轮 | {last}"


class LLMEngine:
    """大语言模型调用引擎

    支持 OpenAI 兼容 API（DeepSeek、通义千问、OpenAI 等）。
    流式输出、对话历史管理、可配置参数。
    """

    def __init__(self, config: dict):
        self.api_base = config.get("api_base", "https://api.deepseek.com")
        self.api_key = config.get("api_key", "")
        self.model = config.get("model", "deepseek-chat")
        self.temperature = config.get("temperature", 0.7)
        self.max_tokens = config.get("max_tokens", 4096)
        self.system_prompt = config.get("system_prompt", "你是一个有用的AI助手。")
        self._client = None
        self.conversation = Conversation(self.system_prompt)

    @property
    def client(self) -> Optional[OpenAI]:
        if not self.api_key:
            return None
        if self._client is None:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.api_base,
            )
        return self._client

    def update_config(self, config: dict):
        """更新配置，当 api_base 或 api_key 变化时重建客户端"""
        changed = False
        for key in ("api_base", "api_key"):
            if key in config and config[key] != getattr(self, key):
                changed = True
                break
        self.api_base = config.get("api_base", self.api_base)
        self.api_key = config.get("api_key", self.api_key)
        self.model = config.get("model", self.model)
        self.temperature = config.get("temperature", self.temperature)
        self.max_tokens = config.get("max_tokens", self.max_tokens)
        system = config.get("system_prompt")
        if system:
            self.system_prompt = system
            self.conversation.set_system_prompt(system)
        if changed:
            self._client = None

    def chat_stream(self, message: str) -> Generator[str, None, None]:
        """流式对话，逐 chunk 返回文本

        Args:
            message: 用户输入

        Yields:
            响应文本片段
        """
        if not self.client:
            yield "⚠️ 请先在设置中配置 API Key"
            return

        self.conversation.add_user(message)
        full_response = ""

        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=self.conversation.messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    full_response += content
                    yield content

            if full_response:
                self.conversation.add_assistant(full_response)

        except Exception as e:
            error_msg = f"请求失败: {str(e)}"
            yield f"\n[错误] {error_msg}"

    def chat(self, message: str) -> str:
        """非流式对话，一次性返回完整文本"""
        return "".join(self.chat_stream(message))

    def clear_history(self):
        """清空对话历史"""
        self.conversation.clear()

    def set_system_prompt(self, prompt: str):
        """设置系统提示词"""
        self.system_prompt = prompt
        self.conversation.set_system_prompt(prompt)
