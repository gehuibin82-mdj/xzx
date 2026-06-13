"""
DeepSeek AI Provider 实现
支持 deepseek-chat 和 deepseek-reasoner 模型

deepseek-reasoner 特殊处理：
- 不支持 temperature/top_p/presence_penalty/frequency_penalty（设置不报错但不生效）
- 返回 reasoning_content（思维链）+ content（最终回答）
- 多轮对话不能传 reasoning_content，否则 400 错误
- 思考时间更长，需要更大超时
"""
import json
import httpx
from typing import Dict, List
from .base import AIBaseProvider, AIAnalysisResult


class DeepSeekProvider(AIBaseProvider):
    """DeepSeek AI Provider"""
    
    BASE_URL = "https://api.deepseek.com/v1"
    
    # 推理模型列表（不需要 temperature 参数）
    REASONER_MODELS = {"deepseek-reasoner", "deepseek-r1"}
    
    def __init__(self, api_key: str, model: str = "deepseek-reasoner", **kwargs):
        super().__init__(api_key, model, **kwargs)
        self.base_url = kwargs.get("base_url", self.BASE_URL)
    
    @property
    def is_reasoner(self) -> bool:
        """是否为推理模型"""
        return self.model.lower() in self.REASONER_MODELS
    
    async def analyze_wrong_question(
        self,
        question_text: str,
        subject: str = "",
        user_answer: str = "",
        correct_answer: str = ""
    ) -> AIAnalysisResult:
        """解析错题"""
        prompt = self._build_analysis_prompt(
            question_text=question_text,
            subject=subject,
            user_answer=user_answer,
            correct_answer=correct_answer
        )
        
        messages = [
            {"role": "system", "content": "你是一位专业的学科教师，擅长分析学生错题并提供针对性的学习建议。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self._chat_completion(messages, temperature=0.7)
            return self._parse_analysis_response(response)
        except Exception as e:
            return AIAnalysisResult(
                solution_hints=[],
                difficulty_points=[],
                mistake_points=[],
                analysis="",
                success=False,
                error_message=str(e)
            )
    
    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """通用对话"""
        return await self._chat_completion(messages, **kwargs)
    
    async def _chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 8192  # 增加token限制，避免解析结果被截断
    ) -> str:
        """调用DeepSeek Chat Completion API"""
        url = f"{self.base_url}/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens
        }
        
        # 推理模型不支持 temperature 等采样参数（设置不报错但不生效，这里直接不传以保持语义清晰）
        if not self.is_reasoner:
            payload["temperature"] = temperature
        
        # 推理模型思考时间更长，超时设为 5 分钟；普通模型 2 分钟
        timeout_seconds = 300.0 if self.is_reasoner else 120.0
        
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                
                message = data["choices"][0]["message"]
                
                # 推理模型返回 reasoning_content（思维链）+ content（最终回答）
                # 对于需要结构化 JSON 的场景，只使用 content
                if self.is_reasoner and message.get("reasoning_content"):
                    # reasoning_content 可用于调试/展示思维过程，但主逻辑只用 content
                    reasoning = message["reasoning_content"]
                    content = message.get("content") or ""
                    if not content and reasoning:
                        # 极端情况：content 为空但 reasoning 有内容，尝试从 reasoning 末尾提取
                        content = reasoning.split("\n\n")[-1] if "\n\n" in reasoning else reasoning
                    return content
                
                # 普通模型直接用 content
                content = message.get("content") or ""
                return content
                
        except httpx.TimeoutException:
            timeout_hint = f"推理模型思考时间较长（已等待{timeout_seconds:.0f}秒）" if self.is_reasoner else ""
            raise TimeoutError(f"AI服务响应超时（{timeout_seconds:.0f}秒），{timeout_hint}可能是网络问题或AI服务负载较高，请稍后重试。")
        except httpx.ConnectError as e:
            raise ConnectionError(f"无法连接到AI服务：{str(e)}，请检查网络连接。")
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise ValueError("AI API Key无效或已过期，请在个人中心重新配置。")
            elif e.response.status_code == 429:
                raise ValueError("AI服务请求过于频繁，请稍后再试。")
            elif e.response.status_code == 400:
                detail = e.response.text
                raise ValueError(f"请求参数错误（可能是messages中包含了reasoning_content）：{detail}")
            else:
                raise RuntimeError(f"AI服务返回错误（HTTP {e.response.status_code}）：{str(e)}")
    
    def _parse_analysis_response(self, response: str) -> AIAnalysisResult:
        """解析AI返回的JSON结果"""
        try:
            # 尝试提取JSON部分（AI有时会包裹在markdown代码块中）
            content = response.strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            data = json.loads(content)
            
            return AIAnalysisResult(
                solution_hints=data.get("solution_hints", []),
                difficulty_points=data.get("difficulty_points", []),
                mistake_points=data.get("mistake_points", []),
                mistake_analysis=data.get("mistake_analysis", ""),
                analysis=data.get("analysis", ""),
                correct_answer=data.get("correct_answer", ""),
                success=True
            )
        except json.JSONDecodeError as e:
            # 如果JSON解析失败，尝试将整段内容作为analysis返回
            return AIAnalysisResult(
                solution_hints=[],
                difficulty_points=[],
                mistake_points=[],
                analysis=response.strip(),
                success=True,
                error_message=f"JSON解析失败，返回原始内容: {str(e)}"
            )
        except Exception as e:
            return AIAnalysisResult(
                solution_hints=[],
                difficulty_points=[],
                mistake_points=[],
                analysis="",
                success=False,
                error_message=str(e)
            )
