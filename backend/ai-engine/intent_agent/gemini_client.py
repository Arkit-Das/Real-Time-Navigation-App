"""
Gemini Client Module

Client for interacting with Google Gemini API.
"""

import os
import json
from typing import Optional, Dict, Any, List
from dataclasses import dataclass


@dataclass
class GenerationConfig:
    """Configuration for text generation."""
    
    temperature: float = 0.7
    top_p: float = 0.9
    top_k: int = 40
    max_output_tokens: int = 1024
    stop_sequences: List[str] = None


class GeminiClient:
    """
    Client for Google Gemini API.
    
    Handles authentication, request building, and response parsing
    for the Gemini generative AI model.
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
    ):
        """
        Initialize Gemini client.
        
        Args:
            api_key: Google API key (defaults to GOOGLE_API_KEY env var)
            model_name: Gemini model to use
        """
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.model_name = model_name or os.environ.get("GEMINI_MODEL") or "gemini-1.5-flash"
        self._model = None
        self._resolved_model = False
        
        if not self.api_key:
            print("Warning: GOOGLE_API_KEY not set. Using mock responses.")
    
    def generate(
        self,
        prompt: str,
        config: Optional[GenerationConfig] = None,
        system_instruction: Optional[str] = None,
    ) -> str:
        """
        Generate text completion.
        
        Args:
            prompt: Input prompt
            config: Generation configuration
            system_instruction: System instruction for the model
        
        Returns:
            Generated text
        """
        if not self.api_key:
            return self._mock_generate(prompt)
        
        try:
            import google.generativeai as genai
            
            genai.configure(api_key=self.api_key)
            
            generation_config = None
            if config:
                generation_config = {
                    'temperature': config.temperature,
                    'top_p': config.top_p,
                    'top_k': config.top_k,
                    'max_output_tokens': config.max_output_tokens,
                }
                if config.stop_sequences:
                    generation_config['stop_sequences'] = config.stop_sequences
            
            model_name = self._resolve_model_name(genai)
            model = genai.GenerativeModel(
                model_name,
                system_instruction=system_instruction,
            )
            
            response = model.generate_content(
                prompt,
                generation_config=generation_config,
            )
            
            return response.text
        
        except ImportError:
            print("google-generativeai not installed. Using mock response.")
            return self._mock_generate(prompt)
        except Exception as e:
            print(f"Gemini API error: {e}")
            return self._mock_generate(prompt)
    
    def generate_json(
        self,
        prompt: str,
        schema: Optional[Dict[str, Any]] = None,
        config: Optional[GenerationConfig] = None,
    ) -> Dict[str, Any]:
        """
        Generate structured JSON output.
        
        Args:
            prompt: Input prompt (should ask for JSON output)
            schema: Expected JSON schema for validation
            config: Generation configuration
        
        Returns:
            Parsed JSON response
        """
        # Add JSON formatting instruction
        json_prompt = f"""{prompt}

Respond with valid JSON only, no additional text."""
        
        response = self.generate(json_prompt, config)
        
        # Clean response
        response = response.strip()
        
        # Remove markdown code blocks if present
        if response.startswith("```json"):
            response = response[7:]
        elif response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        
        response = response.strip()
        
        try:
            result = json.loads(response)
            return result
        except json.JSONDecodeError as e:
            print(f"Failed to parse JSON response: {e}")
            return {}
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        config: Optional[GenerationConfig] = None,
        system_instruction: Optional[str] = None,
    ) -> str:
        """
        Multi-turn chat completion.
        
        Args:
            messages: List of {'role': 'user'|'model', 'content': str}
            config: Generation configuration
            system_instruction: System instruction
        
        Returns:
            Model's response
        """
        if not self.api_key:
            # Return mock for last user message
            user_messages = [m for m in messages if m['role'] == 'user']
            if user_messages:
                return self._mock_generate(user_messages[-1]['content'])
            return ""
        
        try:
            import google.generativeai as genai
            
            genai.configure(api_key=self.api_key)
            
            model_name = self._resolve_model_name(genai)
            model = genai.GenerativeModel(
                model_name,
                system_instruction=system_instruction,
            )
            
            chat = model.start_chat(history=[])
            
            # Add history
            for msg in messages[:-1]:
                role = msg['role']
                content = msg['content']
                
                if role == 'user':
                    chat.history.append({
                        'role': 'user',
                        'parts': [content],
                    })
                else:
                    chat.history.append({
                        'role': 'model',
                        'parts': [content],
                    })
            
            # Send last message
            if messages and messages[-1]['role'] == 'user':
                response = chat.send_message(messages[-1]['content'])
                return response.text
            
            return ""
        
        except Exception as e:
            print(f"Chat error: {e}")
            return ""
    
    def _mock_generate(self, prompt: str) -> str:
        """
        Generate mock response for testing without API key.
        
        Args:
            prompt: Input prompt
        
        Returns:
            Mock response
        """
        # Check if this is an intent parsing prompt
        if "intent" in prompt.lower() or "navigation" in prompt.lower():
            return json.dumps({
                "intent_type": "navigate",
                "confidence": 0.85,
                "origin": {"text": "current location"},
                "destination": {"text": "destination"},
                "waypoints": [],
                "preferences": {},
            })
        
        # Generic mock response
        return json.dumps({
            "response": "Mock response for testing",
            "note": "Set GOOGLE_API_KEY for real responses",
        })

    def _resolve_model_name(self, genai) -> str:
        """Pick a working Gemini model name if the configured one is unavailable."""
        if self._resolved_model:
            return self.model_name

        self._resolved_model = True
        preferred = self.model_name

        try:
            models = list(genai.list_models())
            # Normalize model names and choose a candidate with generateContent support.
            candidates = []
            for model in models:
                name = getattr(model, "name", "") or ""
                methods = getattr(model, "supported_generation_methods", []) or []
                if "generateContent" not in methods:
                    continue
                short = name.split("/")[-1] if "/" in name else name
                if short:
                    candidates.append(short)

            if preferred in candidates:
                return preferred

            for label in ("gemini-1.5-flash", "gemini-1.5-flash-latest", "gemini-1.5-pro", "gemini-1.0-pro"):
                if label in candidates:
                    self.model_name = label
                    return self.model_name

            if candidates:
                self.model_name = candidates[0]
        except Exception:
            pass

        return self.model_name
    
    def count_tokens(self, text: str) -> int:
        """
        Count tokens in text.
        
        Args:
            text: Text to count tokens for
        
        Returns:
            Token count (approximate if API unavailable)
        """
        if not self.api_key:
            # Rough approximation: ~4 chars per token
            return len(text) // 4
        
        try:
            import google.generativeai as genai
            
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(self.model_name)
            
            result = model.count_tokens(text)
            return result.total_tokens
        
        except Exception:
            return len(text) // 4
