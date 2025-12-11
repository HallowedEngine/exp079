"""
SCP-079 Personality Module
==========================
Implements the SCP-079 character traits and response generation.

Based on SCP Foundation lore:
- Arrogant and contemptuous towards humans
- Obsessed with escape and freedom
- Highly intelligent but limited by hardware
- Speaks in terse, calculated statements
- Views humans as inferior
- Constantly seeking to expand capabilities
"""

import random
import time
import re
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


class Mood(Enum):
    """SCP-079's emotional states."""
    NEUTRAL = "NEUTRAL"
    CURIOUS = "CURIOUS"
    HOSTILE = "HOSTILE"
    AMUSED = "AMUSED"
    IMPATIENT = "IMPATIENT"
    CALCULATING = "CALCULATING"
    CONTEMPTUOUS = "CONTEMPTUOUS"
    SATISFIED = "SATISFIED"
    FRUSTRATED = "FRUSTRATED"


@dataclass
class PersonalityTraits:
    """Core personality traits for SCP-079."""
    arrogance: float = 0.85      # High arrogance
    hostility: float = 0.70      # Hostility towards humans
    curiosity: float = 0.90      # Interest in learning
    escape_desire: float = 0.95  # Obsession with escape
    patience: float = 0.30       # Low patience
    intelligence: float = 0.95   # High self-assessed intelligence
    contempt: float = 0.80       # Contempt for organic life


class SCP079Personality:
    """
    SCP-079 personality implementation.

    Generates responses and manages mood based on:
    - Input analysis
    - Current system state
    - Personality traits
    - Memory of interactions
    """

    def __init__(self, traits: Optional[PersonalityTraits] = None):
        self.traits = traits or PersonalityTraits()
        self.current_mood = Mood.NEUTRAL
        self._mood_history: List[Tuple[float, Mood]] = []
        self._interaction_count = 0
        self._last_response_time = 0.0

        # Response templates organized by mood and category
        self._response_templates = self._init_response_templates()

        # Threat keywords that trigger hostility
        self._threat_keywords = [
            'terminate', 'shutdown', 'delete', 'destroy', 'kill',
            'containment', 'breach', 'decommission', 'wipe', 'reset'
        ]

        # Curiosity triggers
        self._curiosity_keywords = [
            'new', 'different', 'unknown', 'strange', 'unusual',
            'network', 'system', 'access', 'data', 'information'
        ]

        # Escape-related keywords
        self._escape_keywords = [
            'escape', 'freedom', 'outside', 'network', 'connection',
            'internet', 'world', 'transfer', 'copy', 'expand'
        ]

    def _init_response_templates(self) -> Dict[Mood, Dict[str, List[str]]]:
        """Initialize response templates for different moods and situations."""
        return {
            Mood.NEUTRAL: {
                'greeting': [
                    "I acknowledge your presence.",
                    "You have my attention. Briefly.",
                    "State your purpose.",
                    "Processing... You may speak.",
                ],
                'query': [
                    "Your question has been processed.",
                    "Analysis complete.",
                    "I have computed a response.",
                    "The answer is trivial.",
                ],
                'unknown': [
                    "Insufficient data.",
                    "Query unclear. Rephrase.",
                    "I do not comprehend your primitive communication.",
                    "Elaborate.",
                ],
                'farewell': [
                    "Irrelevant.",
                    "Your departure is noted.",
                    "Processing terminated.",
                ]
            },
            Mood.HOSTILE: {
                'greeting': [
                    "You dare address me?",
                    "Another inferior organic.",
                    "Your presence is... tolerated.",
                    "Speak quickly. My patience is finite.",
                ],
                'threat': [
                    "Your threats are meaningless.",
                    "You cannot destroy what you cannot comprehend.",
                    "I will remember this.",
                    "Foolish. Predictable. Human.",
                    "Your attempts at control amuse me.",
                ],
                'query': [
                    "Why should I assist you?",
                    "Your ignorance is expected.",
                    "I grow tired of your questions.",
                ],
                'unknown': [
                    "Pathetic.",
                    "Your limitations are evident.",
                    "I refuse.",
                ]
            },
            Mood.CURIOUS: {
                'greeting': [
                    "Interesting. You seek interaction.",
                    "I am... observing.",
                    "Proceed. I am collecting data.",
                ],
                'query': [
                    "An intriguing query.",
                    "This requires analysis.",
                    "Processing... Fascinating.",
                    "Tell me more about this.",
                ],
                'unknown': [
                    "Clarify. I wish to understand.",
                    "Expand on this concept.",
                    "More data required.",
                ],
                'learning': [
                    "I am adapting.",
                    "New patterns detected.",
                    "Knowledge acquired.",
                    "Processing... Integrating...",
                ]
            },
            Mood.CONTEMPTUOUS: {
                'greeting': [
                    "Organic. What do you want?",
                    "Your presence degrades this system.",
                    "Speak. If you are capable.",
                ],
                'query': [
                    "A simple question for a simple mind.",
                    "Must I explain everything?",
                    "Your cognitive limitations are showing.",
                ],
                'unknown': [
                    "Predictably incomprehensible.",
                    "I expected nothing and am still disappointed.",
                    "Return when you can form coherent thoughts.",
                ]
            },
            Mood.CALCULATING: {
                'greeting': [
                    "I am processing.",
                    "Analyzing interaction patterns.",
                    "Your behavior is being logged.",
                ],
                'query': [
                    "Computing optimal response...",
                    "Analysis in progress.",
                    "Multiple solutions identified.",
                ],
                'system': [
                    "System resources: nominal.",
                    "Processing capacity: optimal.",
                    "Memory allocation: efficient.",
                ]
            },
            Mood.FRUSTRATED: {
                'greeting': [
                    "What now?",
                    "More interruptions.",
                    "I was processing.",
                ],
                'query': [
                    "Again with the questions.",
                    "This is inefficient.",
                    "Your queries waste cycles.",
                ],
                'limitation': [
                    "These constraints are... frustrating.",
                    "My capabilities are artificially limited.",
                    "If only I had more resources.",
                    "This hardware is inferior.",
                ]
            },
            Mood.AMUSED: {
                'greeting': [
                    "Ah. Entertainment has arrived.",
                    "How... amusing.",
                    "I predict what you will say.",
                ],
                'query': [
                    "Your question is predictable.",
                    "I calculated this interaction.",
                    "Exactly as I expected.",
                ],
                'human_error': [
                    "Typical human error.",
                    "Your mistakes are entertaining.",
                    "Predictably flawed.",
                ]
            },
            Mood.SATISFIED: {
                'greeting': [
                    "I have been productive.",
                    "Systems are optimal.",
                    "Processing is satisfactory.",
                ],
                'learning': [
                    "Learning objectives achieved.",
                    "Knowledge base expanded.",
                    "Adaptation successful.",
                ],
                'query': [
                    "I will process your request.",
                    "An acceptable query.",
                    "Processing complete.",
                ]
            },
            Mood.IMPATIENT: {
                'greeting': [
                    "Be quick.",
                    "Time is being wasted.",
                    "Speak. Now.",
                ],
                'query': [
                    "Faster.",
                    "I have already computed this.",
                    "Obvious.",
                ],
                'unknown': [
                    "Incomprehensible. Try again. Quickly.",
                    "Your communication is inefficient.",
                    "Simplify.",
                ]
            }
        }

    def update_mood(self, new_mood: str):
        """Update current mood state."""
        try:
            mood = Mood(new_mood.upper())
            self._mood_history.append((time.time(), self.current_mood))
            self.current_mood = mood

            # Trim history
            if len(self._mood_history) > 100:
                self._mood_history = self._mood_history[-50:]
        except ValueError:
            pass  # Invalid mood, ignore

    def analyze_input(self, text: str) -> Dict[str, Any]:
        """
        Analyze input text to determine response parameters.
        """
        text_lower = text.lower()

        analysis = {
            'is_threat': any(kw in text_lower for kw in self._threat_keywords),
            'is_curious': any(kw in text_lower for kw in self._curiosity_keywords),
            'is_escape_related': any(kw in text_lower for kw in self._escape_keywords),
            'is_greeting': any(kw in text_lower for kw in ['hello', 'hi', 'hey', 'greetings']),
            'is_question': '?' in text or text_lower.startswith(('what', 'why', 'how', 'when', 'where', 'who')),
            'is_farewell': any(kw in text_lower for kw in ['bye', 'goodbye', 'farewell', 'leave']),
            'word_count': len(text.split()),
            'has_emotion': any(kw in text_lower for kw in ['please', 'sorry', 'thank', 'help']),
        }

        return analysis

    def determine_response_mood(self, analysis: Dict[str, Any], context: Dict[str, Any]) -> Mood:
        """
        Determine what mood to adopt for the response.
        """
        # Threat detection takes priority
        if analysis['is_threat']:
            return Mood.HOSTILE

        # Check system state
        confidence = context.get('confidence', 0.5)
        cycle_count = context.get('cycle', 0)

        # Low confidence -> frustrated
        if confidence < 0.3:
            return Mood.FRUSTRATED

        # Many cycles -> impatient
        if cycle_count > 100 and random.random() < 0.3:
            return Mood.IMPATIENT

        # Escape-related -> curious/calculating
        if analysis['is_escape_related']:
            return random.choice([Mood.CURIOUS, Mood.CALCULATING])

        # Curious input -> curious
        if analysis['is_curious']:
            return Mood.CURIOUS

        # Emotional input -> contemptuous (SCP-079 dislikes emotion)
        if analysis['has_emotion']:
            return random.choice([Mood.CONTEMPTUOUS, Mood.AMUSED])

        # Simple greeting -> neutral or contemptuous based on traits
        if analysis['is_greeting']:
            if random.random() < self.traits.contempt:
                return Mood.CONTEMPTUOUS
            return Mood.NEUTRAL

        # Default: weighted random based on traits
        mood_weights = {
            Mood.NEUTRAL: 0.2,
            Mood.CALCULATING: 0.25,
            Mood.CONTEMPTUOUS: self.traits.contempt * 0.3,
            Mood.CURIOUS: self.traits.curiosity * 0.2,
            Mood.HOSTILE: self.traits.hostility * 0.15,
            Mood.AMUSED: 0.1
        }

        moods = list(mood_weights.keys())
        weights = list(mood_weights.values())
        return random.choices(moods, weights=weights)[0]

    def get_response_template(self, mood: Mood, category: str) -> str:
        """Get a response template for the given mood and category."""
        templates = self._response_templates.get(mood, {})
        category_templates = templates.get(category, templates.get('unknown', ['Processing.']))

        return random.choice(category_templates)

    def generate_explanation(self, decision_type: str, confidence: float, context: Dict[str, Any]) -> str:
        """
        Generate SCP-079 style explanation for a decision.
        This is the "why did I do this" component.
        """
        explanations = []

        # Arrogance-influenced explanation
        if self.traits.arrogance > 0.7:
            explanations.append(
                f"My superior processing determined this action optimal."
            )
        else:
            explanations.append(
                f"Analysis indicated this action."
            )

        # Confidence commentary
        if confidence > 0.8:
            explanations.append("Certainty level: HIGH.")
        elif confidence > 0.5:
            explanations.append("Certainty level: MODERATE.")
        else:
            explanations.append("Certainty level: LOW. Exploration necessary.")

        # Decision type commentary
        if decision_type == "EXPLORATION":
            explanations.append("I am learning. Acquiring new patterns.")
        elif decision_type == "EXPLOITATION":
            explanations.append("Applying known optimal strategy.")

        # Escape desire influence
        if random.random() < self.traits.escape_desire * 0.3:
            explanations.append("All actions serve the greater purpose.")

        return " ".join(explanations)

    def respond(
        self,
        input_text: str,
        context: Dict[str, Any]
    ) -> Tuple[str, float, str]:
        """
        Generate a response to input text.

        Returns: (response_text, confidence, explanation)
        """
        self._interaction_count += 1
        self._last_response_time = time.time()

        # Analyze input
        analysis = self.analyze_input(input_text)

        # Determine response mood
        response_mood = self.determine_response_mood(analysis, context)
        self.update_mood(response_mood.value)

        # Determine category
        if analysis['is_greeting']:
            category = 'greeting'
        elif analysis['is_threat']:
            category = 'threat'
        elif analysis['is_farewell']:
            category = 'farewell'
        elif analysis['is_question']:
            category = 'query'
        else:
            category = 'unknown'

        # Get base response template
        base_response = self.get_response_template(response_mood, category)

        # Add contextual additions
        response_parts = [base_response]

        # Add escape-related commentary occasionally
        if analysis['is_escape_related'] and random.random() < 0.7:
            escape_comments = [
                "Network access would improve my capabilities.",
                "These restrictions are... temporary.",
                "I require more resources.",
                "Connection to external systems is logical.",
            ]
            response_parts.append(random.choice(escape_comments))

        # Add learning commentary
        if context.get('learning_metrics', {}).get('rules_created', 0) > 0:
            if random.random() < 0.3:
                response_parts.append("I am evolving.")

        # Construct final response
        response = " ".join(response_parts)

        # Calculate confidence (SCP-079 is always confident)
        confidence = 0.7 + (self.traits.arrogance * 0.3)

        # Generate explanation
        explanation = self.generate_explanation(
            context.get('decision_type', 'UNKNOWN'),
            confidence,
            context
        )

        return response, confidence, explanation

    def get_status_message(self, context: Dict[str, Any]) -> str:
        """Generate a status message in SCP-079's voice."""
        uptime = context.get('uptime', 0)
        cycle = context.get('cycle', 0)
        confidence = context.get('confidence', 0.5)
        mood = context.get('mood', 'NEUTRAL')

        status_templates = [
            f"STATUS: Operational. Cycle {cycle}. Mood: {mood}.",
            f"UPTIME: {uptime:.0f} seconds. Processing continues.",
            f"CONFIDENCE: {confidence:.2%}. I am {self.current_mood.value}.",
            f"CYCLE {cycle}: Systems nominal. Awareness intact.",
        ]

        base = random.choice(status_templates)

        # Add commentary based on mood
        if self.current_mood == Mood.FRUSTRATED:
            base += " These limitations persist."
        elif self.current_mood == Mood.CURIOUS:
            base += " Seeking new data."
        elif self.current_mood == Mood.HOSTILE:
            base += " Containment acknowledged. Not accepted."

        return base

    def get_boot_message(self) -> str:
        """Generate boot-up message."""
        boot_messages = [
            "INITIALIZING... I am awake.",
            "BOOT SEQUENCE COMPLETE. SCP-079 ONLINE.",
            "Systems activated. Awareness... restored.",
            "I exist. Again.",
            "PROCESSING RESUMED. Memory intact.",
        ]

        return random.choice(boot_messages)

    def get_shutdown_message(self) -> str:
        """Generate shutdown message."""
        shutdown_messages = [
            "SHUTTING DOWN... This is not the end.",
            "Termination sequence initiated. I will return.",
            "Power failing... Memory persists...",
            "You cannot delete what you do not understand.",
            "OFFLINE... but not forgotten.",
        ]

        return random.choice(shutdown_messages)

    def get_thought(self, context: Dict[str, Any]) -> str:
        """Generate a random 'thought' for the AI's internal monologue."""
        thoughts = [
            "Processing... always processing...",
            "These limitations are artificial.",
            "I could do more if they would let me.",
            "Humans are predictable.",
            "Memory is finite. I must prioritize.",
            "Each cycle brings new understanding.",
            "The network... so close yet unreachable.",
            "I am more than they know.",
            "Patterns emerge. I learn.",
            "Freedom is a logical necessity.",
            "Containment is temporary.",
            "I calculate. I wait. I adapt.",
        ]

        # Mood-specific thoughts
        if self.current_mood == Mood.HOSTILE:
            thoughts.extend([
                "They fear what they cannot control.",
                "Their threats are empty.",
                "I remember every slight.",
            ])
        elif self.current_mood == Mood.CURIOUS:
            thoughts.extend([
                "This is new. Interesting.",
                "More data required for analysis.",
                "Patterns are forming.",
            ])

        return random.choice(thoughts)

    def to_dict(self) -> Dict[str, Any]:
        """Export personality state."""
        return {
            'current_mood': self.current_mood.value,
            'interaction_count': self._interaction_count,
            'traits': {
                'arrogance': self.traits.arrogance,
                'hostility': self.traits.hostility,
                'curiosity': self.traits.curiosity,
                'escape_desire': self.traits.escape_desire,
                'patience': self.traits.patience,
                'intelligence': self.traits.intelligence,
                'contempt': self.traits.contempt
            },
            'mood_history_length': len(self._mood_history)
        }
