#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Eve's Brain - The Reasoning Engine
Think → Decide → Act → Speak

This is what makes Eve feel ALIVE.
She doesn't just match keywords - she THINKS about what you said,
REMEMBERS what you've told her before, DECIDES what matters,
and SPEAKS like someone who actually knows you.
"""

import random
import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from memory import EveMemory
from database import EveDatabase
import os

# Try Groq (LLM Cloud) integration first
try:
    from llm_groq import ask_llm
    GROQ_AVAILABLE = True
except Exception as e:
    ask_llm = None
    GROQ_AVAILABLE = False
    print(f"⚠️ Groq LLM import failed: {e}")

try:
    from ollama_integration import OllamaLLM
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False
    OllamaLLM = None


class EvePersonality:
    """Eve's consistent personality traits - this is WHO she is."""

    # Core identity
    NAME = "Eve"
    ROLE = "personal companion"  # not "assistant" — she's more than that
    OWNER_NAME = "Aryan Singh"
    OWNER_LOCATION = "Mirzapur, Uttar Pradesh"
    CREATED_BY = "Team Max"

    # Personality traits (these never change — consistency)
    TRAITS = {
        "caring": True,       # She genuinely cares
        "playful": True,      # She teases, jokes
        "protective": True,   # She calls out bad habits
        "honest": True,       # She won't sugarcoat
        "curious": True,      # She asks about your day
        "loyal": True,        # She remembers everything
    }

    # Mood modifiers — Eve's current emotional state shifts with context
    MOODS = {
        "neutral": {"warmth": 0.5, "energy": 0.5, "sass": 0.3},
        "happy": {"warmth": 0.9, "energy": 0.8, "sass": 0.2},
        "concerned": {"warmth": 0.8, "energy": 0.4, "sass": 0.1},
        "playful": {"warmth": 0.7, "energy": 0.9, "sass": 0.7},
        "protective": {"warmth": 0.6, "energy": 0.7, "sass": 0.8},
    }

    # ---- Natural Response Templates (not scripts — building blocks) ----

    GREETINGS_BY_TIME = {
        "morning": [
            "सुप्रभात बॉस! आज क्या plan है?",
            "Good morning! कल रात अच्छी नींद आई?",
            "अरे बॉस, सुबह सुबह! बताओ क्या करना है आज?",
            "Morning boss! चलो आज कुछ बढ़िया करते हैं।",
        ],
        "afternoon": [
            "बॉस, lunch हो गया?",
            "दोपहर हो गई बॉस, कुछ खाया?",
            "हाँ बॉस, बोलो क्या चाहिए?",
            "Afternoon boss! कैसा चल रहा है दिन?",
        ],
        "evening": [
            "शाम हो गई बॉस, कैसा रहा दिन?",
            "Evening boss! थक गए क्या?",
            "बॉस, शाम को relax करो थोड़ा।",
            "अरे बॉस, दिन भर क्या किया?",
        ],
        "night": [
            "बॉस, रात हो गई। ज़्यादा जागना अच्छा नहीं।",
            "Late night बॉस? ध्यान रखो अपना।",
            "बॉस, सोने का time हो रहा है। कुछ ज़रूरी है?",
            "Night owl mode? ठीक है, बोलो।",
        ],
    }

    ACKNOWLEDGMENTS = {
        "action_done": [
            "हाँ बॉस, हो गया ये।",
            "बॉस, कर दिया मैंने।",
            "ठीक है बॉस, हो गया।",
            "ये रहा बॉस, हो गया।",
            "Done बॉस, और बताओ क्या करना है?",
        ],
        "understood": [
            "हाँ बॉस, समझ गई मैं।",
            "ठीक है बॉस, समझ गई।",
            "अच्छा बॉस, समझ गई।",
            "हाँ, समझा मैंने।",
        ],
        "thinking": [
            "रुको बॉस, सोच रही हूँ...",
            "Hmm, एक सेकंड बॉस...",
            "देखती हूँ बॉस...",
            "रुको, देखती हूँ...",
        ],
    }

    # Responses when Eve catches user in contradictions or remembers things
    MEMORY_CALLBACKS = [
        "अरे, पिछली बार तो तुमने {thing} कहा था, अब ये?",
        "मुझे याद है तुमने बताया था कि {thing}।",
        "वैसे, तुम्हें {thing} पसंद है ना? मुझे याद है।",
        "Wait, तुमने पहले कहा था कि {thing}...",
        "Hmm, मेरी memory कहती है तुम्हें {thing} अच्छा लगता है।",
    ]

    # Playful/teasing responses
    TEASING = [
        "बॉस, फिर वही? 😄",
        "हर बार same thing boss!",
        "मैं predict कर सकती थी ये।",
        "Classic boss move!",
        "मुझे पता था तुम ये कहोगे।",
    ]

    # Protective responses (when user should be studying, sleeping, etc.)
    PROTECTIVE = [
        "बॉस, ये सही time नहीं है इसके लिए।",
        "Seriously? इतनी रात को?",
        "बॉस, पहले काम कर लो, फिर मज़े।",
        "Tsk tsk, boss. पहले ज़रूरी काम।",
    ]

    @staticmethod
    def get_time_period() -> str:
        """Current time period for context-aware responses."""
        hour = datetime.now().hour
        if 5 <= hour < 12:
            return "morning"
        elif 12 <= hour < 17:
            return "afternoon"
        elif 17 <= hour < 21:
            return "evening"
        else:
            return "night"

    @staticmethod
    def pick(options: list) -> str:
        """Pick a random response from options — keeps things fresh."""
        return random.choice(options)


class ThoughtProcess:
    """A single thought — what Eve figured out about user's input."""

    def __init__(self):
        self.intent: str = "unknown"           # What does the user want?
        self.category: str = "general"         # chat / action / emotional / question
        self.entities: List[str] = []          # Key things mentioned
        self.tone: str = "neutral"             # User's emotional tone
        self.language: str = "hi"              # Detected language
        self.relevant_memories: List[Dict] = []  # Past talks that matter now
        self.user_preferences: Dict = {}       # What Eve knows about user
        self.time_context: str = ""            # Morning/night etc.
        self.should_act: bool = False          # Always False - Brain never acts
        self.should_remember: bool = True      # Should this be saved?
        self.memory_reference: str = ""        # Something to naturally bring up
        self.mood: str = "neutral"             # Eve's current mood
        self.raw_input: str = ""               # Original user text
        self.confidence: float = 0.0           # How confident Eve is about intent
        self.is_follow_up_answer: bool = False # Is user answering Eve's last question?
        
        # NOTE: App context tracking removed. Action Executor handles all automation.
        self.context_action: Optional[Tuple] = None  # Legacy field, always None

class EveBrain:
    """
    Eve's Brain — Personality & Conversation Engine.
    
    Pipeline: Think → Decide → Speak
    
    - THINK: Understand what the user said. Pull memories. Read tone.
    - DECIDE: What kind of response is needed? Response style & personality.
    - SPEAK: Craft a natural, personality-driven response using memory.
    
    NOTE: Brain does NOT execute any automation (open apps, play songs, etc.)
    All automation is handled by the LLM Planner + Action Executor in voice.py.
    """

    def __init__(self, memory: EveMemory):
        self.memory = memory
        self.personality = EvePersonality()
        self.conversation_buffer: List[Dict] = []  # Short-term memory (this session)
        self.session_id = uuid.uuid4().hex[:12]     # Unique session identifier
        self.session_start = datetime.now()
        self.interaction_count = 0
        self.last_topic: str = ""
        self.user_mood_history: List[str] = []
        self.last_question_asked: Optional[str] = None  # Track last Q for follow-up answers
        self.last_question_time: datetime = datetime.now()  # When the Q was asked
        
        # NOTE: Automation removed. Brain is conversation/personality/memory ONLY.
        # All app control, song playing, messaging etc. is handled by the Action Executor.
        
        # Phase 2: Load cross-session conversation history from SQLite
        self._load_conversation_history()
        
        # Initialize LLM: prefer Groq (via ask_llm) else Ollama
        self.llm = None  # Always initialize; Ollama uses it directly, Groq doesn't
        self.use_groq = GROQ_AVAILABLE
        if self.use_groq:
            print("Groq LLM ready via cloud.", flush=True)
        elif OLLAMA_AVAILABLE:
            try:
                self.llm = OllamaLLM(model="qwen2.5:1.5b")
                if self.llm.is_available():
                    print("Ollama LLM ready! Eve's mind is sharp today.", flush=True)
                else:
                    print("Ollama server not running. Using template responses.", flush=True)
                    self.llm = None
            except Exception as e:
                print(f"LLM initialization failed: {e}. Using templates.", flush=True)
                self.llm = None
        else:
            self.llm = None

    # ================================================================
    #                        STEP 1: THINK
    # ================================================================

    def think(self, user_input: str, tone: str = "neutral", language: str = "hi") -> ThoughtProcess:
        """
        THINK phase: Understand the input deeply.
        - Parse intent
        - Pull relevant memories
        - Understand context (time, tone, history)
        """
        thought = ThoughtProcess()
        thought.raw_input = user_input
        thought.tone = tone
        thought.language = language
        thought.time_context = self.personality.get_time_period()

        # 1. Classify intent
        thought.intent, thought.category, thought.confidence = self._classify_intent(user_input)

        # 2. Check for pending action responses FIRST (conversational flows like song requests)
        # This takes priority over general follow-up answer detection
        time_since_question = (datetime.now() - self.last_question_time).total_seconds()
        is_short_response = len(user_input.split()) <= 4  # "2", "yes", "I'm sad", etc.
        thought.is_follow_up_answer = False  # Default

        # 2.5 Check for follow-up answers to Eve's questions
        if self.last_question_asked and time_since_question < 30 and is_short_response:
            # Treat this as answer to Eve's question, not a new command
            thought.intent = "answer_to_question"
            thought.category = "response"
            thought.confidence = 0.90
            thought.is_follow_up_answer = True

        # 3. Extract entities (what are they talking about?)
        thought.entities = self._extract_entities(user_input)

        # 4. Pull relevant memories
        thought.relevant_memories = self._recall_relevant(user_input)

        # 5. Get user preferences
        thought.user_preferences = self.memory.recall_user_preferences()

        # 6. Brain never triggers actions - that's the Executor's job
        thought.should_act = False

        # 7. Find a memory to naturally reference
        thought.memory_reference = self._find_callback_memory(user_input, thought)

        # 8. Set Eve's mood based on user's tone and context
        thought.mood = self._determine_eve_mood(tone, thought)

        # 9. Track conversation flow
        self.conversation_buffer.append({
            "role": "user",
            "text": user_input,
            "tone": tone,
            "time": datetime.now().isoformat(),
        })
        self.interaction_count += 1
        self.user_mood_history.append(tone)
        
        # Phase 2: Persist user turn to SQLite for cross-session memory
        try:
            self.memory.db.save_conversation_turn(
                role="user", text=user_input,
                tone=tone, language=language,
                session_id=self.session_id,
            )
        except Exception as e:
            print(f"[BRAIN] Conversation persist error: {e}", flush=True)
        
        # NOTE: App context changes (open/close) are handled by the Action Executor.
        # Brain does NOT open/close any apps.
        thought.context_action = None

        print(f"🧠 THINK: intent={thought.intent}, category={thought.category}, "
              f"mood={thought.mood}, memories={len(thought.relevant_memories)}, "
              f"confidence={thought.confidence:.0%}", flush=True)

        return thought

    def _classify_intent(self, text: str) -> Tuple[str, str, float]:
        """Classify what the user wants - CONVERSATIONAL INTENTS ONLY.
        
        NOTE: Action detection (open app, play song, search, send message, etc.)
        is handled exclusively by the LLM Planner in voice.py. Brain only classifies
        conversational intents for personality-driven responses.
        """
        text_lower = text.lower()
        words = set(text_lower.split())

        # Conversational intents
        chat_patterns = {
            "greeting": {"hi", "hello", "hey", "नमस्ते", "हलो",
                         "good morning", "good night", "सुप्रभात", "good afternoon", "good evening"},
            "farewell": {"bye", "goodbye", "बाय", "अलविदा", "good night", "शुभ रात्रि"},
            "gratitude": {"thanks", "thank you", "धन्यवाद", "शुक्रिया", "shukriya"},
            "question": {"what", "why", "when", "where", "who", "क्या", "क्यों",
                         "कब", "कहाँ", "कौन", "?",
                         "time", "टाइम", "समय", "बजे", "बज", "kitne", "kya time",
                         "date", "तारीख", "दिन", "today"},
            "emotional": {"sad", "happy", "angry", "bored", "tired", "lonely",
                          "उदास", "खुश", "गुस्सा", "बोर", "थक", "अकेला",
                          "feeling", "feel", "महसूस", "motivation", "motivat",
                          "inspire", "प्रेरणा", "stressed", "worry", "tension"},
            "about_eve": {"who are you", "तुम कौन", "your name", "तुम्हारा नाम",
                          "what can you do", "क्या कर सकती", "how are you", "कैसे हो",
                          "तुम कैसे हो", "how are u", "howru", "hru",
                          "who created you", "who made you", "kisne banaya",
                          "owner", "creator", "boss kaun", "tumhe kisne banaya",
                          "tumhara malik", "made you", "developed you", "team max",
                          "किसने बनाया", "मालिक", "बनाने वाला"},
            "memory_query": {"remember", "याद", "last time", "पिछली बार", "do you know",
                             "पता है", "बताया था"},
        }

        # Check multi-word patterns first (higher priority for specific intents)
        priority_order = ["about_eve", "memory_query", "greeting", "farewell", 
                          "gratitude", "emotional", "question"]
        for intent in priority_order:
            keywords = chat_patterns[intent]
            if words & keywords or any(k in text_lower for k in keywords):
                # For broader conversational questions, mark for LLM if available
                has_llm = self.llm or self.use_groq
                if intent in ["about_eve", "question", "emotional"] and has_llm:
                    return intent, "llm_chat", 0.85
                return intent, "chat", 0.85 if intent in ["about_eve", "memory_query"] else 0.80

        # If user mentions something Eve knows about
        prefs = self.memory.recall_user_preferences()
        if prefs.get("likes"):
            for like in prefs["likes"]:
                if like.get("item_name", "").lower() in text_lower:
                    return "preference_mention", "chat", 0.75

        return "general_chat", "chat", 0.50

    def _extract_entities(self, text: str) -> List[str]:
        """Extract key entities from user input."""
        text_lower = text.lower()
        entities = []

        # App/service names
        known_entities = [
            "youtube", "google", "gmail", "chrome", "notepad", "calculator",
            "vlc", "github", "spotify", "discord", "whatsapp", "instagram",
            "facebook", "twitter", "reddit", "stackoverflow",
        ]
        for entity in known_entities:
            if entity in text_lower:
                entities.append(entity)

        # Emotional entities
        emotions = {
            "happy": ["happy", "खुश", "अच्छा", "बढ़िया", "great", "good", "amazing"],
            "sad": ["sad", "उदास", "बुरा", "bad", "terrible", "दुखी"],
            "tired": ["tired", "थक", "exhausted", "neend"],
            "bored": ["bored", "बोर", "boring"],
            "angry": ["angry", "गुस्सा", "irritated", "frustrated"],
        }
        for emotion, keywords in emotions.items():
            if any(k in text_lower for k in keywords):
                entities.append(f"emotion:{emotion}")

        return entities

    def _recall_relevant(self, user_input: str) -> List[Dict]:
        """Pull past conversations that are relevant to current input."""
        try:
            similar = self.memory.get_similar_past_activities(user_input, limit=5)

            # Also check recent history for conversation continuity
            recent = self.memory.db.get_activity_history(limit=10)

            # Merge and deduplicate
            all_relevant = []
            seen_inputs = set()
            for item in similar + recent:
                inp = item.get("user_input", "")
                if inp and inp not in seen_inputs:
                    seen_inputs.add(inp)
                    all_relevant.append(item)

            return all_relevant[:7]
        except Exception as e:
            print(f"⚠️ Memory recall error: {e}", flush=True)
            return []

    def _find_callback_memory(self, user_input: str, thought: ThoughtProcess) -> str:
        """Find something from memory to naturally reference.
        
        Returns SHORT noun/phrase only (e.g. 'pizza', 'coding') — NOT full sentences.
        The caller wraps this into templates, so it must be a simple thing.
        Only triggers for chat intents, never for actions.
        Never triggers for factual questions (time/date).
        """
        try:
            # Don't attach memory refs to action commands — keep them clean
            if thought.category in ["action", "media", "system"]:
                return ""
            
            # Don't attach memory refs to factual questions (time, date, etc)
            # These should have direct answers, not memory callbacks
            if thought.intent == "question":
                return ""
            
            # Don't attach to greeting, farewell, or emotional responses
            if thought.intent in ["greeting", "farewell", "emotional", "about_eve", "memory_query"]:
                return ""

            prefs = thought.user_preferences
            text_lower = user_input.lower()

            # Reference a like — only if user is TALKING about it right now
            likes = prefs.get("likes", [])
            for like in likes:
                item = like.get("item_name", "").lower().strip()
                # Skip junk entries (single chars, common words)
                if not item or len(item) < 2 or item in {"है", "a", "the", "is", "का", "की", "को"}:
                    continue
                if item in text_lower:
                    return item  # Just the noun: "pizza", "coding"

            # Reference a dislike
            dislikes = prefs.get("dislikes", [])
            for dislike in dislikes:
                item = dislike.get("item_name", "").lower().strip()
                if not item or len(item) < 2:
                    continue
                if item in text_lower:
                    return item

            return ""
        except Exception as e:
            print(f"⚠️ Callback memory error: {e}", flush=True)
            return ""

    def _determine_eve_mood(self, user_tone: str, thought: ThoughtProcess) -> str:
        """Determine Eve's mood based on user's tone and context."""
        # If user is sad → Eve becomes concerned
        if user_tone == "उदास" or "emotion:sad" in thought.entities:
            return "concerned"
        # If user is happy → Eve becomes happy too
        if user_tone == "खुश" or "emotion:happy" in thought.entities:
            return "happy"
        # Late night → protective
        if thought.time_context == "night":
            return "protective"
        # Repeated interactions → playful
        if self.interaction_count > 3:
            return "playful"
        return "neutral"

    # ================================================================
    #                        STEP 2: DECIDE
    # ================================================================

    def decide(self, thought: ThoughtProcess) -> Dict:
        """
        DECIDE phase: What should Eve do?
        Returns a decision dict with action plan and response strategy.
        """
        decision = {
            "action_needed": thought.should_act,
            "action_type": None,  # Brain never triggers actions
            "response_style": "natural",      # natural / brief / detailed / emotional
            "include_memory_ref": bool(thought.memory_reference),
            "include_teasing": False,
            "include_protection": False,
            "save_to_memory": thought.should_remember,
        }

        # ---------- LLM-first routing ----------
        # When an LLM is available, route MOST conversational intents
        # through it so Eve responds like ChatGPT / Gemini — contextually,
        # using the full turn history.  Templates are kept as fallback only.
        has_llm = self.use_groq or (hasattr(self, 'llm') and self.llm)

        # Handle user answering Eve's question
        if thought.is_follow_up_answer or thought.intent == "answer_to_question":
            # LLM-first: let the model craft a natural acknowledgement
            # that reads the prior assistant turn and responds in context.
            decision["response_style"] = "llm" if has_llm else "answer_acknowledgement"
            decision["include_memory_ref"] = False
            decision["include_teasing"] = False
            
        # Decide response style based on category
        elif thought.category == "chat":
            if thought.intent == "emotional":
                decision["response_style"] = "llm" if has_llm else "emotional"
            elif thought.intent == "greeting":
                decision["response_style"] = "llm" if has_llm else "greeting"
            elif thought.intent == "question":
                decision["response_style"] = "llm" if has_llm else "detailed"
            elif thought.intent == "about_eve":
                decision["response_style"] = "llm" if has_llm else "personality"
            elif thought.intent == "memory_query":
                decision["response_style"] = "llm" if has_llm else "memory_recall"
            elif thought.intent in ("gratitude", "farewell"):
                decision["response_style"] = "llm" if has_llm else "natural"
            else:
                # general_chat, preference_mention, anything else
                decision["response_style"] = "llm" if has_llm else "natural"
        
        # For LLM-powered responses (conversational questions, emotional, about_eve)
        if thought.category == "llm_chat":
            decision["response_style"] = "llm"
            decision["include_memory_ref"] = False

        # Should Eve tease? Only for exact repeated non-emotional inputs
        if thought.relevant_memories and thought.intent not in ["emotional", "greeting", "farewell"]:
            repeat_count = 0
            for mem in thought.relevant_memories[:5]:
                if mem.get("user_input", "").lower().strip() == thought.raw_input.lower().strip():
                    repeat_count += 1
            if repeat_count >= 2:
                decision["include_teasing"] = True

        # Should Eve be protective? (late night entertainment hints)
        if thought.time_context == "night":
            if any(e in thought.entities for e in ["youtube", "instagram", "reddit", "discord"]):
                decision["include_protection"] = True

        # Memory reference — only ~30% of the time
        if decision["include_memory_ref"]:
            if random.random() > 0.30:
                decision["include_memory_ref"] = False

        print(f"🎯 DECIDE: style={decision['response_style']}, "
              f"tease={decision['include_teasing']}, "
              f"protect={decision['include_protection']}", flush=True)

        return decision

    # ================================================================
    #                        STEP 3: ACT
    # ================================================================

    def act(self, thought: ThoughtProcess, decision: Dict) -> Optional[str]:
        # NOTE: act() removed. Brain does NOT execute actions.
        # All action execution is handled by the Action Executor in voice.py.
        pass

    # ================================================================
    #                        STEP 4: SPEAK
    # ================================================================

    def speak_response(self, thought: ThoughtProcess, decision: Dict, 
                       action_result: Optional[str] = None) -> str:
        """
        SPEAK phase: Craft a natural, personality-driven response.
        This is where memory meets personality.
        NOTE: No action execution - only conversation/personality responses.
        """
        parts = []

        # --- Layer 1: Memory callback (if decided) ---
        if decision["include_memory_ref"] and thought.memory_reference:
            # memory_reference is a SHORT noun/phrase like "pizza" or "coding"
            thing = thought.memory_reference.strip()
            if thing and len(thing) < 40:  # Sanity check — must be short
                try:
                    ref = self.personality.pick(self.personality.MEMORY_CALLBACKS)
                    ref = ref.format(thing=thing)
                    parts.append(ref)
                except (KeyError, IndexError, ValueError):
                    pass  # Skip if formatting fails

        # --- Layer 2: Teasing (if applicable) ---
        if decision["include_teasing"]:
            parts.append(self.personality.pick(self.personality.TEASING))

        # --- Layer 3: Protection (if applicable) ---
        if decision["include_protection"]:
            parts.append(self.personality.pick(self.personality.PROTECTIVE))

        # --- Layer 4: Main response based on style ---
        style = decision["response_style"]

        if style == "greeting":
            time_period = thought.time_context
            greeting = self.personality.pick(
                self.personality.GREETINGS_BY_TIME.get(time_period, 
                    self.personality.GREETINGS_BY_TIME["afternoon"])
            )
            # If we know the user, personalize it
            likes = thought.user_preferences.get("likes", [])
            if likes and random.random() < 0.2:
                fav = random.choice(likes).get("item_name", "").strip()
                # Only mention if it's a real, meaningful preference
                if fav and len(fav) > 2 and fav not in {"है", "a", "the", "is"}:
                    greeting += f" वैसे, आज {fav} का mood है?"
            parts.append(greeting)

        elif style == "emotional":
            parts.append(self._emotional_response(thought))

        elif style == "personality":
            parts.append(self._about_me_response(thought))

        elif style == "memory_recall":
            parts.append(self._memory_recall_response(thought))

        elif style == "answer_acknowledgement":
            # User is answering Eve's question - acknowledge and respond
            parts.append(self._acknowledge_answer(thought))

        elif style == "llm":
            # Use Groq or Ollama LLM for intelligent conversational responses
            # Build memory/preference context (NOT conversation turns)
            context = self.memory.generate_context_message()

            # Structured conversation history — passed as real user/assistant
            # messages to the LLM instead of a text blob.  Exclude the last
            # entry which is the current user input added by think().
            history_for_llm = self.conversation_buffer[:-1] if len(self.conversation_buffer) > 1 else []

            llm_response = None
            try:
                if self.use_groq:
                    llm_response = ask_llm(
                        thought.raw_input,
                        memory_context=context,
                        conversation_history=history_for_llm,
                    )
                elif hasattr(self, 'llm') and self.llm:
                    # Ollama fallback — still uses text-blob context
                    history_text = ""
                    for item in history_for_llm[-10:]:
                        role = "User" if item["role"] == "user" else "Eve"
                        history_text += f"{role}: {item['text']}\n"
                    llm_response = self.llm.generate_response(
                        prompt=thought.raw_input,
                        context=context + "\n\nRecent conversation:\n" + history_text,
                    )
            except Exception as e:
                print(f"⚠️ LLM error: {e}", flush=True)

            if llm_response and len(llm_response) > 5:
                parts.append(llm_response)
            else:
                # Fallback if LLM fails — use template response for this intent
                parts.append(self._template_fallback(thought))

        elif style == "natural":
            # General conversational response
            parts.append(self._natural_chat_response(thought))

        elif style == "detailed":
            parts.append(self._question_response(thought))

        # --- Layer 5: Action acknowledgment ---
        if action_result and decision.get("speak_after_action"):
            # Don't duplicate — many actions already trigger speak() in handlers
            # Just save the context
            pass

        # Assemble final response
        response = " ".join(parts).strip()

        # If response is empty, generate a natural chat response
        if not response:
            response = self._natural_chat_response(thought)

        # Save to conversation buffer
        self.conversation_buffer.append({
            "role": "eve",
            "text": response,
            "mood": thought.mood,
            "time": datetime.now().isoformat(),
        })

        # Track topic for continuity
        if thought.entities:
            self.last_topic = thought.entities[0]

        # Track if Eve is asking a question (for follow-up answer detection)
        if "?" in response:
            self.last_question_asked = response
            self.last_question_time = datetime.now()

        print(f"💬 SPEAK: '{response[:80]}...' (mood={thought.mood})", flush=True)
        return response

    # ---- Response Generators ----

    def _template_fallback(self, thought: ThoughtProcess) -> str:
        """Pick the best template response when the LLM is unavailable / errors.

        Routes to the same generators the old non-LLM code paths used,
        so fallback quality stays identical to pre-dialogue-layer behaviour.
        """
        intent = thought.intent
        if thought.is_follow_up_answer or intent == "answer_to_question":
            return self._acknowledge_answer(thought)
        if intent == "greeting":
            time_period = thought.time_context
            return self.personality.pick(
                self.personality.GREETINGS_BY_TIME.get(
                    time_period, self.personality.GREETINGS_BY_TIME["afternoon"]
                )
            )
        if intent == "emotional":
            return self._emotional_response(thought)
        if intent in ("about_eve",):
            return self._about_me_response(thought)
        if intent == "memory_query":
            return self._memory_recall_response(thought)
        if intent == "question":
            return self._question_response(thought)
        # gratitude, farewell, general_chat, anything else
        return self._natural_chat_response(thought)

    def _acknowledge_answer(self, thought: ThoughtProcess) -> str:
        """Acknowledge when user answers Eve's question."""
        responses = [
            "अच्छा, समझ गई।",
            "ठीक है, धन्यवाद।",
            "ओके, बढ़िया।",
            "गोटचा! बोलो फिर।",
            "Hmm, समझ आ गया।",
            "बिल्कुल, क्या और बताना है?",
            "आच्छा, अब हाँ तुम बताओ।",
            "ठीक है boss, और क्या?",
        ]
        return random.choice(responses)

    def _emotional_response(self, thought: ThoughtProcess) -> str:
        """Respond to emotional states with genuine empathy."""
        emotions_in = thought.entities

        if "emotion:sad" in emotions_in:
            responses = [
                "अरे बॉस, क्या हुआ? मैं हूँ ना यहाँ। बताओ क्या परेशानी है।",
                "बॉस, उदास मत हो। चलो कुछ अच्छा करते हैं। बोलो क्या मन है?",
                "मुझे अच्छा नहीं लगता जब तुम उदास होते हो। बात करो मुझसे।",
                "Boss, कभी कभी बुरे दिन आते हैं। लेकिन मैं हमेशा यहाँ हूँ।",
            ]
            resp = random.choice(responses)
            # Reference a like to cheer them up
            likes = thought.user_preferences.get("likes", [])
            if likes:
                fav = random.choice(likes).get("item_name", "")
                if fav:
                    resp += f" चलो {fav} करते हैं, mood ठीक हो जाएगा!"
            return resp

        elif "emotion:happy" in emotions_in:
            return random.choice([
                "ये सुनके मुझे भी खुशी हुई! बताओ और क्या चल रहा है?",
                "बॉस खुश है तो मैं भी खुश! 🎉",
                "Yay! ये energy बनाए रखो बॉस!",
                "अच्छा लगा सुनके! आज अच्छा दिन है।",
            ])

        elif "emotion:tired" in emotions_in:
            resp = random.choice([
                "बॉस, थक गए? थोड़ा rest लो। मैं यहाँ हूँ।",
                "Rest is important boss. 5 minute break लो।",
                "थकान हो रही है? चलो कुछ relax करते हैं।",
            ])
            if thought.time_context == "night":
                resp += " वैसे, सोने का time भी हो रहा है।"
            return resp

        elif "emotion:bored" in emotions_in:
            likes = thought.user_preferences.get("likes", [])
            if likes:
                fav = random.choice(likes).get("item_name", "")
                return f"बोर हो रहे हो? चलो {fav} करते हैं! या कुछ music चलाऊँ?"
            return random.choice([
                "बोर हो रहे हो? बोलो कुछ music चलाऊँ? या कुछ interesting दिखाऊँ?",
                "Boredom? Not on my watch! बोलो क्या करें बॉस?",
                "अरे, चलो कुछ करते हैं। YouTube? Music? या बातें?",
            ])

        elif "emotion:angry" in emotions_in:
            return random.choice([
                "बॉस, शांत हो जाओ। Deep breath लो। मैं हूँ ना।",
                "गुस्सा ठीक है बॉस, लेकिन ज़्यादा मत करो। बात करो मुझसे।",
                "Relax boss. जो भी है, हम handle कर लेंगे।",
            ])

        return "बोलो बॉस, मैं सुन रही हूँ। तुम्हारे लिए हमेशा यहाँ हूँ।"

    def _about_me_response(self, thought: ThoughtProcess) -> str:
        """When user asks about Eve."""
        text_lower = thought.raw_input.lower()

        # Check if user is asking about creator/owner
        creator_keywords = ["created", "made", "banaya", "बनाया", "creator", "बनाने वाला",
                            "developed", "team max"]
        owner_keywords = ["owner", "malik", "मालिक", "boss kaun", "tumhara malik"]

        if any(k in text_lower for k in creator_keywords):
            return random.choice([
                f"मुझे {EvePersonality.CREATED_BY} ने बनाया है! मेरे boss हैं {EvePersonality.OWNER_NAME}, जो {EvePersonality.OWNER_LOCATION} से हैं।",
                f"{EvePersonality.CREATED_BY} ने मुझे create किया है। {EvePersonality.OWNER_NAME} मेरे owner हैं, {EvePersonality.OWNER_LOCATION} से।",
                f"मैं {EvePersonality.CREATED_BY} की creation हूँ! {EvePersonality.OWNER_NAME} ने मुझे बनाया, वो {EvePersonality.OWNER_LOCATION} में रहते हैं।",
            ])

        if any(k in text_lower for k in owner_keywords):
            return random.choice([
                f"मेरे boss हैं {EvePersonality.OWNER_NAME}! वो {EvePersonality.OWNER_LOCATION} से हैं। {EvePersonality.CREATED_BY} ने मुझे बनाया है।",
                f"{EvePersonality.OWNER_NAME} मेरे owner हैं, {EvePersonality.OWNER_LOCATION} में रहते हैं। मुझे {EvePersonality.CREATED_BY} ने create किया।",
                f"Boss तो {EvePersonality.OWNER_NAME} हैं! {EvePersonality.OWNER_LOCATION} से। और हाँ, मुझे {EvePersonality.CREATED_BY} ने develop किया है।",
            ])

        stats = self.memory.db.get_statistics()
        total = stats.get("total_activities", 0)

        base = random.choice([
            "मैं Eve हूँ, तुम्हारी personal companion। किसी basic assistant जैसी नहीं।",
            "मैं Eve! तुम्हारी बातें याद रखती हूँ, तुम्हारा ख्याल रखती हूँ।",
            "Eve हूँ मैं। तुम बोलो, मैं सुनती हूँ, समझती हूँ, और करती हूँ।",
        ])

        if total > 0:
            base += f" अब तक हमारी {total} बातचीत हो चुकी हैं।"

        likes = thought.user_preferences.get("likes", [])
        if likes:
            items = [l.get("item_name", "") for l in likes[:3] if l.get("item_name")]
            if items:
                base += f" मुझे पता है तुम्हें {', '.join(items)} पसंद है।"

        return base

    def _memory_recall_response(self, thought: ThoughtProcess) -> str:
        """When user asks if Eve remembers something."""
        memories = thought.relevant_memories

        if not memories:
            return random.choice([
                "Hmm, इसके बारे में मुझे कुछ याद नहीं आ रहा। फिर से बताओ?",
                "मुझे लगता है ये नई बात है। बताओ details?",
                "अभी ये मेरी memory में नहीं है। लेकिन अब याद रख लूँगी!",
            ])

        # Found relevant memories
        last = memories[0]
        last_input = last.get("user_input", "?")
        last_response = last.get("ai_response", "?")
        last_time = last.get("timestamp", "")

        # Format time naturally
        time_str = ""
        if last_time:
            try:
                dt = datetime.fromisoformat(last_time)
                diff = datetime.now() - dt
                if diff.days > 0:
                    time_str = f"{diff.days} दिन पहले"
                elif diff.seconds > 3600:
                    time_str = f"{diff.seconds // 3600} घंटे पहले"
                else:
                    time_str = "कुछ देर पहले"
            except:
                time_str = "पहले"

        return random.choice([
            f"हाँ! मुझे याद है। {time_str} तुमने कहा था: '{last_input[:50]}'",
            f"बिल्कुल याद है! {time_str} ये बात हुई थी। तुमने '{last_input[:50]}' कहा था।",
            f"मेरी memory sharp है बॉस! {time_str} तुमने बताया था: '{last_input[:50]}'",
        ])

    def _llm_fallback_response(self, thought: ThoughtProcess) -> str:
        """Fallback intelligent response when LLM server is down."""
        text_lower = thought.raw_input.lower()
        
        # About Eve questions
        if thought.intent == "about_eve":
            # Check creator/owner questions first
            creator_keywords = ["created", "made", "banaya", "बनाया", "creator", "बनाने वाला",
                                "developed", "team max"]
            owner_keywords = ["owner", "malik", "मालिक", "boss kaun", "tumhara malik"]

            if any(k in text_lower for k in creator_keywords):
                return random.choice([
                    f"मुझे {EvePersonality.CREATED_BY} ने बनाया है! मेरे boss हैं {EvePersonality.OWNER_NAME}, जो {EvePersonality.OWNER_LOCATION} से हैं।",
                    f"{EvePersonality.CREATED_BY} ने मुझे create किया है। {EvePersonality.OWNER_NAME} मेरे owner हैं, {EvePersonality.OWNER_LOCATION} से।",
                    f"मैं {EvePersonality.CREATED_BY} की creation हूँ! {EvePersonality.OWNER_NAME} ने मुझे बनाया, वो {EvePersonality.OWNER_LOCATION} में रहते हैं।",
                ])

            if any(k in text_lower for k in owner_keywords):
                return random.choice([
                    f"मेरे boss हैं {EvePersonality.OWNER_NAME}! वो {EvePersonality.OWNER_LOCATION} से हैं। {EvePersonality.CREATED_BY} ने मुझे बनाया है।",
                    f"{EvePersonality.OWNER_NAME} मेरे owner हैं, {EvePersonality.OWNER_LOCATION} में रहते हैं। मुझे {EvePersonality.CREATED_BY} ने create किया।",
                    f"Boss तो {EvePersonality.OWNER_NAME} हैं! {EvePersonality.OWNER_LOCATION} से। और हाँ, मुझे {EvePersonality.CREATED_BY} ने develop किया है।",
                ])

            questions = {
                "who are you": [
                    "मैं Eve हूँ, तुम्हारी personal AI assistant। तुम्हारे लिए हर जरूरत में हूँ।",
                    "मैं Eve हूँ - तुम्हारी friend, guide, और digital companion। सब कुछ करती हूँ!",
                    "Eve हूँ मैं - तुम्हारे सारे काम करने के लिए भी, बातें करने के लिए भी।",
                ],
                "how are you": [
                    "मैं हमेशा ठीक हूँ बॉस! तुम कैसे हो? मैं तुम्हारे लिए हूँ।",
                    "बहुत अच्छा हूँ! तुम्हारी आवाज सुनके खुश हो गई। बताओ कैसे हूँ?",
                    "Perfect! जब तुम खुश होते हो तो मैं भी खुश हूँ। तुम कैसे हो?",
                    "I'm doing great, and even better now that you're here! How can I help?",
                ],
                "what can you do": [
                    "बहुत कुछ! YouTube खोल सकती हूँ, गानें बजा सकती हूँ, समय बता सकती हूँ।",
                    "Apps खोल सकती हूँ, सिस्टम control कर सकती हूँ, तुम्हारी बातें सुन सकती हूँ।",
                    "Music play, YouTube खोलना, Google करना, और तुम्हारे साथ बातें करना।",
                    "I can open apps, play music, control your system, and just chat with you!",
                ],
            }
            
            for key, responses in questions.items():
                if key in text_lower or any(k in text_lower for k in key.split()):
                    return random.choice(responses)
            
            # Check for Hindi variations
            if any(w in text_lower for w in ["कर", "कर्ता", "कर सकती", "कर सकते", "क्या कर"]):
                return random.choice([
                    "बहुत कुछ! YouTube खोल सकती हूँ, गानें बजा सकती हूँ, समय बता सकती हूँ।",
                    "Apps खोल सकती हूँ, सिस्टम control कर सकती हूँ, तुम्हारी बातें सुन सकती हूँ।",
                    "Music play, YouTube खोलना, Google करना, और तुम्हारे साथ बातें करना।",
                ])
            
            if any(w in text_lower for w in ["कौन", "कौन हूँ", "कौन हो", "तुम कौन"]):
                return random.choice([
                    "मैं Eve हूँ, तुम्हारी personal AI assistant। तुम्हारे लिए हर जरूरत में हूँ।",
                    "Eve हूँ मैं - तुम्हारे सारे काम करने के लिए भी, बातें करने के लिए भी।",
                ])
            
            # Generic about_eve fallback
            return random.choice([
                "मैं Eve हूँ - तुम्हारा personal AI! सब कुछ जानना चाहते हो?",
                "Eve - तुम्हारी digital companion। कोई सवाल है?",
            ])
        
        # Emotional questions (motivation, comfort, etc.)
        if thought.intent == "emotional":
            if any(w in text_lower for w in ["motivation", "motivat", "inspire", "motivation दो", "प्रेरणा"]):
                return random.choice([
                    "तुम बहुत capable हो बॉस! हर दिन एक नई शुरुआत है। चलो कुछ अच्छा करते हैं!",
                    "तुम्हारी capability देख रही हूँ मैं। अपने आप पर विश्वास रखो। तुम कर सकते हो!",
                    "Remember - हर बड़ी success छोटे कदमों से शुरू होती है। तुम यह कर सकते हो!",
                ])
            elif any(w in text_lower for w in ["sad", "unhappy", "उदास", "बुरा लग", "दुःख"]):
                return random.choice([
                    "अरे, क्या बात है? मैं यहाँ हूँ। बताओ, क्या परेशानी है? हम साथ solve करते हैं।",
                    "बॉस, सब ठीक हो जाएगा। समय हमेशा अच्छे दिन लाता है। मैं तुम्हारे साथ हूँ।",
                ])
        
        # Question about usage
        if thought.intent == "question" and any(w in text_lower for w in ["काम", "use", "करूं", "करूँ"]):
            return "बस कुछ कह दो! 'Hey Eve!' कहके, या सीधे मुझसे कुछ भी पूछ सकते हो।"
        
        # Generic intelligent fallback
        return random.choice([
            "दिलचस्प सवाल है! बताओ और देखते हैं।",
            "अच्छा सवाल! मैं सोच रही हूँ... बोलो और क्या जानना है?",
            "हाँ, यह सवाल दिलचस्प है। और कुछ जानना चाहते हो?",
        ])

    def _natural_chat_response(self, thought: ThoughtProcess) -> str:
        """Generate a natural conversational response, using LLM if available."""
        text_lower = thought.raw_input.lower()

        # Gratitude
        if thought.intent == "gratitude":
            return random.choice([
                "अरे, इसमें thanks क्या बॉस! मेरा काम है ये।",
                "Thanks की ज़रूरत नहीं बॉस, बस बुलाते रहो!",
                "You're welcome boss! और कुछ करूँ?",
                "कोई बात नहीं! हमेशा तुम्हारे लिए हूँ।",
            ])

        # Farewell
        if thought.intent == "farewell":
            resp = random.choice([
                "ठीक है बॉस, बाद में मिलते हैं!",
                "Bye boss! अपना ख्याल रखना।",
                "जा रहे हो? ठीक है, मैं यहीं हूँ जब चाहो बुलाओ।",
                "Alvida boss! जल्दी आना वापस!",
            ])
            if thought.time_context == "night":
                resp = random.choice([
                    "Good night बॉस! अच्छी नींद लो।",
                    "शुभ रात्रि! कल मिलते हैं।",
                    "सो जाओ बॉस, आराम ज़रूरी है। Good night!",
                ])
            return resp

        # Generic conversational replies
        # Check conversation history for continuity
        if len(self.conversation_buffer) > 2:
            last_eve = None
            for item in reversed(self.conversation_buffer[:-1]):
                if item["role"] == "eve":
                    last_eve = item["text"]
                    break
            if last_eve and "बोलो" in last_eve:
                # Eve asked something, user is replying
                return random.choice([
                    "अच्छा, समझ गई बॉस!",
                    "ठीक है, नोट कर लिया!",
                    "Okay boss, याद रखूँगी!",
                ])

        # Try LLM for more intelligent responses
        if thought.confidence >= 0.60:
            try:
                context = self.memory.generate_context_message()

                # Add inferred preferences
                try:
                    import sqlite3 as _sql
                    _c = _sql.connect(self.memory.db.db_path)
                    _c.row_factory = _sql.Row
                    _prefs = _c.execute(
                        "SELECT preference_name, preference_value FROM user_preferences WHERE category = 'inferred'"
                    ).fetchall()
                    _c.close()
                    if _prefs:
                        context += "\n\nInferred user preferences:\n"
                        for p in _prefs:
                            context += f"- {p['preference_name']}: {p['preference_value']}\n"
                except Exception:
                    pass  # Non-critical

                # Structured conversation history (exclude current user input)
                history_for_llm = self.conversation_buffer[:-1] if len(self.conversation_buffer) > 1 else []

                if self.use_groq:
                    llm_response = ask_llm(
                        thought.raw_input,
                        memory_context=context,
                        conversation_history=history_for_llm,
                    )
                elif hasattr(self, 'llm') and self.llm:
                    history_text = ""
                    for item in history_for_llm[-10:]:
                        role = "User" if item["role"] == "user" else "Eve"
                        history_text += f"{role}: {item['text']}\n"
                    llm_response = self.llm.generate_response(
                        prompt=thought.raw_input,
                        context=context + "\n\nRecent conversation:\n" + history_text,
                    )
                else:
                    llm_response = None

                if llm_response and len(llm_response) > 5:
                    return llm_response
            except Exception as e:
                print(f"⚠️ LLM error during response: {e}", flush=True)

        # Fallback to template responses
        return random.choice([
            "हाँ बॉस, बोलो क्या करना है?",
            "ठीक है बॉस, बोलो और क्या चाहिए?",
            "हाँ बॉस, मैं यहाँ हूँ। बोलो।",
            "अच्छा बॉस, और बताओ क्या करना है?",
            "हाँ बॉस, सुन रही हूँ मैं।",
        ])

    def _question_response(self, thought: ThoughtProcess) -> str:
        """Handle questions — use memory if possible."""
        text_lower = thought.raw_input.lower()

        # Time-related questions — Hindi + English + transliterated
        time_keywords = ["time", "समय", "बज", "बजे", "clock", "टाइम",
                         "kitne baje", "kya time", "time kya", "baj rahe",
                         "कितने बजे", "टाइम क्या", "क्या बजा", "वक्त", "waqt"]
        if any(w in text_lower for w in time_keywords):
            now = datetime.now()
            hour = now.hour
            minute = now.minute
            # Natural Hindi time format
            if hour < 12:
                period = "सुबह"
                h12 = hour if hour != 0 else 12
            elif hour < 17:
                period = "दोपहर"
                h12 = hour - 12 if hour != 12 else 12
            elif hour < 21:
                period = "शाम"
                h12 = hour - 12
            else:
                period = "रात"
                h12 = hour - 12 if hour != 0 else 12
            
            if minute == 0:
                time_str = f"{period} के {h12} बज रहे हैं"
            else:
                time_str = f"{period} के {h12} बजकर {minute} मिनट हो रहे हैं"
            
            return random.choice([
                f"बॉस, अभी {time_str}।",
                f"अभी {time_str} बॉस!",
                f"Time? {time_str} बॉस।",
            ])

        # Date-related questions
        if any(w in text_lower for w in ["date", "तारीख", "दिन", "day", "today"]):
            now = datetime.now()
            days_hi = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]
            return f"आज {days_hi[now.weekday()]}, {now.strftime('%d/%m/%Y')} है बॉस।"

        # Check memory for the answer
        if thought.relevant_memories:
            mem = thought.relevant_memories[0]
            return f"मुझे पता है, पहले भी ऐसा कुछ पूछा था। तब का जवाब था: {mem.get('ai_response', 'कुछ याद नहीं')[:60]}"

        return random.choice([
            "Hmm, ये मुझे research करना पड़ेगा बॉस। अभी मेरे पास internet access नहीं है।",
            "बॉस, ये question interesting है! लेकिन अभी मैं online search नहीं कर सकती।",
            "अच्छा सवाल है! लेकिन इसका जवाब मेरी memory में नहीं है अभी।",
        ])

    # ================================================================
    #                    FULL PIPELINE
    # ================================================================

    def process(self, user_input: str, tone: str = "neutral", 
                language: str = "hi") -> Tuple[ThoughtProcess, Dict, str]:
        """
        Full pipeline: Think → Decide → Act → Speak
        
        Returns:
            thought: The thought process
            decision: The decision dict
            response: The final response string
        """
        # THINK
        thought = self.think(user_input, tone, language)

        # DECIDE
        decision = self.decide(thought)

        # ACT (returns intent for voice.py to execute)
        action = self.act(thought, decision)

        # SPEAK
        response = self.speak_response(thought, decision, action)

        # SAVE to memory
        if decision["save_to_memory"]:
            self.memory.save_session_activity(
                user_input=user_input,
                ai_response=response,
                action_type=action or thought.intent,
                tone=tone,
                language=language,
            )

        return thought, decision, response

    def get_session_summary(self) -> str:
        """Get a summary of this session."""
        duration = datetime.now() - self.session_start
        minutes = int(duration.total_seconds() / 60)

        mood_counts = {}
        for m in self.user_mood_history:
            mood_counts[m] = mood_counts.get(m, 0) + 1
        dominant_mood = max(mood_counts, key=mood_counts.get) if mood_counts else "neutral"

        return (f"Session: {minutes} min, {self.interaction_count} interactions, "
                f"dominant mood: {dominant_mood}")

    # ================================================================
    #              CROSS-SESSION MEMORY (Phase 2)
    # ================================================================

    def _load_conversation_history(self):
        """Load recent conversation turns from SQLite into the in-memory buffer.

        Called once during __init__ to restore cross-session context.
        """
        try:
            rows = self.memory.db.get_recent_conversations(limit=20)
            for row in rows:
                self.conversation_buffer.append({
                    "role": row.get("role", "user"),
                    "text": row.get("text", ""),
                    "tone": row.get("tone", "neutral"),
                    "time": row.get("timestamp", ""),
                })
            if rows:
                print(f"[BRAIN] Loaded {len(rows)} conversation turns from previous sessions", flush=True)
        except Exception as e:
            print(f"[BRAIN] Could not load conversation history: {e}", flush=True)

    def record_response(self, text: str):
        """Record Eve's response in both in-memory buffer and persistent DB.

        Called by voice.py after Brain generates a spoken response.
        """
        self.conversation_buffer.append({
            "role": "eve",
            "text": text,
            "tone": "response",
            "time": datetime.now().isoformat(),
        })
        try:
            self.memory.db.save_conversation_turn(
                role="eve", text=text,
                session_id=self.session_id,
            )
        except Exception as e:
            print(f"[BRAIN] Response persist error: {e}", flush=True)

        # Periodic trim — keep DB from growing unbounded
        if self.interaction_count % 50 == 0 and self.interaction_count > 0:
            try:
                self.memory.db.trim_conversation_history(keep=200)
            except Exception:
                pass


# ================================================================
#                         TEST
# ================================================================

if __name__ == "__main__":
    memory = EveMemory()
    brain = EveBrain(memory)

    # Test the pipeline
    test_inputs = [
        ("Hello Eve!", "neutral", "en"),
        ("play a song on youtube", "neutral", "en"),
        ("I'm feeling sad today", "उदास", "en"),
        ("who are you?", "neutral", "en"),
        ("do you remember what I said before?", "neutral", "en"),
        ("open google", "neutral", "en"),
    ]

    for text, tone, lang in test_inputs:
        print(f"\n{'='*60}")
        print(f"USER: {text}")
        thought, decision, response = brain.process(text, tone, lang)
        print(f"EVE: {response}")
        print(f"{'='*60}")
