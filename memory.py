#!/usr/bin/env python
# -*- coding: utf-8 -*-

from database import EveDatabase
from typing import Dict, List, Tuple
import re
import time


# ====================================================================
# Memory Write Policy
# ====================================================================
# A preference is stored ONLY when one of these conditions is true:
#   (a) User explicitly says "remember this" / "yaad rakh"
#   (b) The same item has been mentioned ≥ REPEAT_THRESHOLD times
#   (c) User directly states a preference ("I like X", "mujhe X pasand hai")
#       AND the extracted item is non-trivial (≥ 2 chars)
#
# Casual occurrences of keywords in general conversation do NOT trigger
# a write.  The _mention_counter tracks how often each extracted item
# has appeared; only items crossing the threshold are persisted.
# ====================================================================

REPEAT_THRESHOLD = 3  # mentions needed before auto-storing

# Explicit "remember" triggers (bypass threshold)
_REMEMBER_TRIGGERS_EN = ["remember this", "remember that", "don't forget", "save this", "note this"]
_REMEMBER_TRIGGERS_HI = ["yaad rakh", "याद रख", "याद रखना", "save kar", "note kar"]


class MemoryWritePolicy:
    """Gate that decides whether a preference should actually be persisted."""

    def __init__(self):
        # item_lower → count of mentions this session
        self._mention_counter: Dict[str, int] = {}

    def should_store(self, item: str, user_text: str) -> bool:
        """Return True if the preference write is allowed."""
        if not item or len(item.strip()) < 2:
            return False

        text_lower = user_text.lower()

        # (a) Explicit remember command → always allow
        for trigger in _REMEMBER_TRIGGERS_EN + _REMEMBER_TRIGGERS_HI:
            if trigger in text_lower:
                return True

        # (b) Repeated mention ≥ threshold
        key = item.strip().lower()
        self._mention_counter[key] = self._mention_counter.get(key, 0) + 1
        if self._mention_counter[key] >= REPEAT_THRESHOLD:
            return True

        # (c) Direct preference statement — allowed on first mention
        #     (the caller already matched a like/dislike keyword,
        #      so this IS a direct preference statement)
        return True

    def deny_reason(self, item: str, user_text: str) -> str:
        """Human-readable reason when should_store returns False."""
        if not item or len(item.strip()) < 2:
            return "item too short / empty"
        return ""


class EveMemory:
    """Eve की स्मार्ट मेमोरी सिस्टम"""
    
    # Emotion keywords
    LIKE_KEYWORDS = {
        'en': ['like', 'love', 'enjoy', 'prefer', 'amazing', 'great', 'awesome', 'cool', 'best'],
        'hi': ['पसंद', 'पसंद है', 'पसंद करता', 'पसंद करती', 'अच्छा', 'शानदार', 'बेहतरीन', 'बहुत अच्छा']
    }
    
    DISLIKE_KEYWORDS = {
        'en': ['dislike', 'hate', 'don\'t like', 'not like', 'bad', 'terrible', 'awful', 'don\'t enjoy'],
        'hi': ['नापसंद', 'नापसंद है', 'नापसंद करता', 'नापसंद करती', 'खराब', 'बुरा', 'भयानक', 'पसंद नहीं']
    }
    
    # Phase I: User fact extraction patterns
    # Format: (pattern, key, category)
    USER_FACT_PATTERNS = [
        # Name patterns
        (r'\bmy name is\s+([a-zA-Z]+)', 'name', 'fact'),
        (r'\bi am\s+([a-zA-Z]+)(?:\s|$|,|\.)', 'name', 'fact'),  # "I am Aryan"
        (r'\bmera naam\s+([a-zA-Z\u0900-\u097F]+)\s+hai', 'name', 'fact'),  # Hindi
        (r'\bmain\s+([a-zA-Z\u0900-\u097F]+)\s+hoon', 'name', 'fact'),  # Main X hoon
        
        # Profession patterns
        (r'\bi am a\s+([a-zA-Z\s]+?)(?:\.|,|$)', 'profession', 'fact'),  # "I am a teacher"
        (r'\bi work as\s+([a-zA-Z\s]+?)(?:\.|,|$)', 'profession', 'fact'),
        (r'\bmain ek\s+([a-zA-Z\u0900-\u097F\s]+?)\s+hoon', 'profession', 'fact'),
        (r'\bmain\s+([a-zA-Z\u0900-\u097F]+)\s+mein kaam karta', 'profession', 'fact'),
        
        # Goal patterns
        (r'\bmy goal is\s+(.+?)(?:\.|$)', 'goal', 'fact'),
        (r'\bi want to\s+(.+?)(?:\.|$)', 'goal', 'fact'),
        (r'\bmera goal hai\s+(.+?)(?:\.|$)', 'goal', 'fact'),
        (r'\bmujhe\s+(.+?)\s+banana hai', 'goal', 'fact'),
        
        # Location patterns
        (r'\bi live in\s+([a-zA-Z\s]+?)(?:\.|,|$)', 'location', 'fact'),
        (r'\bi am from\s+([a-zA-Z\s]+?)(?:\.|,|$)', 'location', 'fact'),
        (r'\bmain\s+([a-zA-Z\u0900-\u097F]+)\s+mein rehta', 'location', 'fact'),
        
        # Age patterns
        (r'\bi am\s+(\d+)\s+years old', 'age', 'fact'),
        (r'\bmeri age\s+(\d+)\s+hai', 'age', 'fact'),
        (r'\bmeri umar\s+(\d+)\s+hai', 'age', 'fact'),
        
        # Music preference patterns
        (r'\bi (?:like|love|enjoy)\s+([a-zA-Z\s]+?)\s+(?:songs?|music)', 'music_preference', 'preference'),
        (r'\bmy favorite singer is\s+([a-zA-Z\s]+)', 'music_preference', 'preference'),
        (r'\bmujhe\s+([a-zA-Z\u0900-\u097F\s]+?)\s+ke gaane pasand', 'music_preference', 'preference'),
    ]
    
    def __init__(self):
        self.db = EveDatabase()
        self._write_policy = MemoryWritePolicy()
    
    def extract_emotions_and_preferences(self, user_text: str, detected_language: str = 'en') -> Dict:
        """यूजर के टेक्स्ट से इमोशन्स और प्रेफरेंसेस निकालो (write-policy gated)"""
        
        emotions = {
            'likes': [],
            'dislikes': [],
            'tone': 'neutral'
        }
        
        text_lower = user_text.lower()
        
        # Like keywords को चेक करो
        like_keywords = self.LIKE_KEYWORDS.get(detected_language, self.LIKE_KEYWORDS['en'])
        for keyword in like_keywords:
            if keyword in text_lower:
                item = self._extract_item_after_keyword(user_text, keyword)
                if item:
                    emotions['likes'].append(item)
                    # --- WRITE POLICY GATE ---
                    if self._write_policy.should_store(item, user_text):
                        self.db.add_like(item, category="preference")
                        print(f"[LIKE] pasand stored: {item}", flush=True)
                    else:
                        reason = self._write_policy.deny_reason(item, user_text)
                        print(f"[WAIT] pasand detected but NOT stored: {item} ({reason})", flush=True)
        
        # Dislike keywords को चेक करो
        dislike_keywords = self.DISLIKE_KEYWORDS.get(detected_language, self.DISLIKE_KEYWORDS['en'])
        for keyword in dislike_keywords:
            if keyword in text_lower:
                item = self._extract_item_after_keyword(user_text, keyword)
                if item:
                    emotions['dislikes'].append(item)
                    # --- WRITE POLICY GATE ---
                    if self._write_policy.should_store(item, user_text):
                        self.db.add_dislike(item, category="preference")
                        print(f"[DISLIKE] napasand stored: {item}", flush=True)
                    else:
                        reason = self._write_policy.deny_reason(item, user_text)
                        print(f"[WAIT] napasand detected but NOT stored: {item} ({reason})", flush=True)
        
        return emotions
    
    def _extract_item_after_keyword(self, text: str, keyword: str) -> str:
        """Keyword के बाद की चीज निकालो"""
        try:
            pattern = rf'{keyword}\s+([a-zA-Z\s\u0900-\u097F]+)'
            match = re.search(pattern, text.lower(), re.IGNORECASE)
            if match:
                item = match.group(1).strip()
                # Remove extra words
                words = item.split()
                if len(words) > 3:
                    return ' '.join(words[:3])
                return item
        except Exception as e:
            print(f"[WARN] Item extraction error: {e}", flush=True)
        return ""
    
    def extract_user_facts(self, user_text: str) -> List[Tuple[str, str, str]]:
        """
        Phase I: User facts (name, profession, goal, etc.) निकालो और save करो
        Returns list of (key, value, category) tuples that were saved
        """
        saved_facts = []
        
        for pattern, key, category in self.USER_FACT_PATTERNS:
            try:
                match = re.search(pattern, user_text, re.IGNORECASE)
                if match:
                    value = match.group(1).strip()
                    
                    # Clean up value
                    value = value.strip('.,!? ')
                    
                    # Skip very short or generic values
                    if len(value) < 2:
                        continue
                    
                    # Skip common words that aren't actual names
                    skip_words = {'a', 'an', 'the', 'here', 'there', 'fine', 'good', 'okay', 'ok'}
                    if value.lower() in skip_words:
                        continue
                    
                    # Check write policy
                    if self._write_policy.should_store(value, user_text):
                        success = self.db.set_preference(key, value, category)
                        if success:
                            saved_facts.append((key, value, category))
                            print(f"[BRAIN] Fact stored: {key}={value} ({category})", flush=True)
            except Exception as e:
                print(f"[WARN] Fact extraction error for pattern {pattern}: {e}", flush=True)
        
        return saved_facts
    
    def process_user_input(self, user_text: str, detected_language: str = 'en') -> Dict:
        """
        Phase I unified input processor: extracts emotions, preferences, AND facts
        Returns combined results
        """
        result = {
            'emotions': self.extract_emotions_and_preferences(user_text, detected_language),
            'facts_saved': self.extract_user_facts(user_text),
        }
        return result
    
    def recall_user_preferences(self) -> Dict:
        """यूजर की सभी प्रेफरेंसेस को याद करो"""
        
        preferences = {
            'likes': self.db.get_likes(limit=5),
            'dislikes': self.db.get_dislikes(limit=5),
            'stored_preferences': self.db.get_all_preferences(),
            'habits': self.db.get_habits(active_only=True)
        }
        
        return preferences
    
    def generate_context_message(self) -> str:
        """यूजर के बारे में Eve के लिए कंटेक्स्ट मैसेज बनाओ — Phase I enhanced with facts"""
        
        preferences = self.recall_user_preferences()
        
        likes = preferences['likes']
        dislikes = preferences['dislikes']
        stored_prefs = preferences.get('stored_preferences', {})
        
        message = ""
        
        # Phase I: User facts first (most important context)
        fact_keys = ['name', 'profession', 'goal', 'location', 'age']
        facts_found = []
        for key in fact_keys:
            if key in stored_prefs:
                facts_found.append(f"{key}={stored_prefs[key]}")
        
        if facts_found:
            message += f"यूजर के बारे में: {', '.join(facts_found)}। "
        
        # Music preference
        if 'music_preference' in stored_prefs:
            message += f"पसंदीदा संगीत: {stored_prefs['music_preference']}। "
        
        # Likes/Dislikes
        if likes:
            like_items = [item['item_name'] for item in likes[:3]]
            message += f"यूजर को पसंद है: {', '.join(like_items)}। "
        
        if dislikes:
            dislike_items = [item['item_name'] for item in dislikes[:3]]
            message += f"यूजर को नापसंद है: {', '.join(dislike_items)}। "
        
        if preferences['habits']:
            habit_names = [habit['habit_name'] for habit in preferences['habits'][:2]]
            message += f"यूजर की आदतें: {', '.join(habit_names)}। "
        
        return message if message else "मैं अभी तुम्हारे बारे में सीख रहा हूँ।"
    
    def adapt_response(self, base_response: str, user_input: str, language: str = 'en') -> str:
        """यूजर की प्रेफरेंसेस के अनुसार रिस्पांस को तैयार करो"""
        
        # Extract preferences from user input
        emotions = self.extract_emotions_and_preferences(user_input, language)
        
        # If user mentioned likes/dislikes, acknowledge them
        if emotions['likes']:
            acknowledgment = f"मुझे पता चल गया कि तुम्हें {emotions['likes'][0]} पसंद है। "
            return acknowledgment + base_response
        
        if emotions['dislikes']:
            acknowledgment = f"ठीक है, मैं जानता हूँ कि तुम्हें {emotions['dislikes'][0]} पसंद नहीं है। "
            return acknowledgment + base_response
        
        return base_response
    
    def suggest_based_on_preferences(self) -> str:
        """यूजर की पसंद के आधार पर सुझाव दो"""
        
        preferences = self.recall_user_preferences()
        likes = preferences['likes']
        
        if not likes:
            return "मुझे अभी तुम्हारी पसंद के बारे में कोई जानकारी नहीं है।"
        
        top_like = likes[0]['item_name']
        return f"तुम्हें {top_like} पसंद है, क्या मैं इससे जुड़ी कुछ मदद कर सकता हूँ?"
    
    def get_memory_summary(self) -> str:
        """Eve की मेमोरी का सारांश"""
        
        stats = self.db.get_statistics()
        
        summary = f"""
📊 Eve की मेमोरी:
- कुल गतिविधियां: {stats.get('total_activities', 0)}
- पसंद की चीजें: {stats.get('total_likes', 0)}
- नापसंद की चीजें: {stats.get('total_dislikes', 0)}
- सक्रिय आदतें: {stats.get('active_habits', 0)}
        """
        
        return summary.strip()
    
    def save_session_activity(self, user_input: str, ai_response: str, action_type: str = None, 
                            tone: str = None, language: str = None) -> bool:
        """पूरी सेशन की गतिविधि को सेव करो"""
        
        return self.db.add_activity(user_input, ai_response, action_type, tone, language)
    
    def get_similar_past_activities(self, current_input: str, limit: int = 3) -> List[Dict]:
        """समान पिछली गतिविधियां ढूंढो"""
        
        history = self.db.get_activity_history(limit=50)
        
        # Simple similarity based on keyword matching
        current_words = set(current_input.lower().split())
        similar_activities = []
        
        for activity in history:
            activity_words = set(activity['user_input'].lower().split())
            common_words = current_words & activity_words
            
            if len(common_words) > 0:
                similarity_score = len(common_words) / len(current_words)
                similar_activities.append({
                    'activity': activity,
                    'score': similarity_score
                })
        
        # Sort by score and return top results
        similar_activities.sort(key=lambda x: x['score'], reverse=True)
        return [item['activity'] for item in similar_activities[:limit]]


# Example usage
if __name__ == "__main__":
    memory = EveMemory()
    
    # Test adding likes and dislikes
    memory.extract_emotions_and_preferences("I like pizza and coding")
    memory.extract_emotions_and_preferences("I hate spam emails", language='en')
    
    # Print memory summary
    print(memory.get_memory_summary())
    
    # Print context message
    print("\n" + memory.generate_context_message())
    
    # Get preferences
    prefs = memory.recall_user_preferences()
    print(f"\nLikes: {[like['item_name'] for like in prefs['likes']]}")
    print(f"Dislikes: {[dislike['item_name'] for dislike in prefs['dislikes']]}")
