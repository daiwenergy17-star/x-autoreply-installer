
from typing import Literal


AITask = Literal[
    "reply",
    "summary",
    "translation",
    "priority"
]


class AIEngine:

    def __init__(self):
        self.name = "THE METRIC AI ENGINE"
        self.version = "0.2.0"

    def process(
        self,
        task: AITask,
        content: str,
        language: str = "th"
    ) -> dict:

        if not content.strip():
            raise ValueError("Content cannot be empty")

        if task == "reply":
            result = self._reply(content)

        elif task == "summary":
            result = self._summary(content)

        elif task == "translation":
            result = self._translation(
                content,
                language
            )

        elif task == "priority":
            result = self._priority(content)

        else:
            raise ValueError("Unsupported AI task")

        return {
            "engine": self.name,
            "version": self.version,
            "task": task,
            "result": result
        }

    def detect_intent(self, content: str) -> str:
        text = content.lower()

        patterns = {
            "price_inquiry": [
                "ราคา", "กี่บาท", "เท่าไหร่",
                "price", "cost"
            ],
            "purchase_intent": [
                "สั่งซื้อ", "ซื้อเลย", "เอา 1",
                "สนใจซื้อ", "order", "buy"
            ],
            "delivery_inquiry": [
                "จัดส่ง", "ส่งของ", "พัสดุ",
                "เลขพัสดุ", "tracking", "delivery"
            ],
            "complaint": [
                "ร้องเรียน", "เสียหาย", "มีปัญหา",
                "ไม่พอใจ", "ชำรุด", "complaint"
            ],
            "product_inquiry": [
                "รายละเอียดสินค้า", "คุณสมบัติ",
                "ใช้งานอย่างไร", "สินค้า",
                "product", "รายละเอียด"
            ],
            "greeting": [
                "สวัสดี", "ดีครับ", "หวัดดี",
                "hello", "hi"
            ]
        }

        for intent, keywords in patterns.items():
            if any(word in text for word in keywords):
                return intent

        return "general_inquiry"

    def _reply(self, content: str) -> str:
        intent = self.detect_intent(content)

        replies = {
            "price_inquiry": (
                "ขอบคุณที่สนใจสินค้าครับ "
                "รบกวนแจ้งสินค้าที่สนใจ "
                "เพื่อให้ตรวจสอบราคาให้ได้ถูกต้องครับ"
            ),
            "purchase_intent": (
                "ขอบคุณที่สนใจสั่งซื้อครับ "
                "รบกวนแจ้งชื่อสินค้าและจำนวนที่ต้องการ "
                "เพื่อดำเนินการตรวจสอบคำสั่งซื้อครับ"
            ),
            "delivery_inquiry": (
                "ขอบคุณที่สอบถามเรื่องการจัดส่งครับ "
                "รบกวนแจ้งเลขคำสั่งซื้อ "
                "เพื่อช่วยตรวจสอบสถานะพัสดุครับ"
            ),
            "complaint": (
                "ขออภัยในปัญหาที่เกิดขึ้นครับ "
                "รบกวนแจ้งรายละเอียดและข้อมูลสินค้า "
                "เพื่อให้ตรวจสอบและช่วยแก้ไขครับ"
            ),
            "product_inquiry": (
                "ขอบคุณที่สนใจสินค้าครับ "
                "รบกวนแจ้งชื่อสินค้าที่ต้องการทราบข้อมูล "
                "เพื่อให้ข้อมูลเพิ่มเติมครับ"
            ),
            "greeting": (
                "สวัสดีครับ ยินดีให้บริการครับ "
                "มีอะไรให้ช่วยเหลือสอบถามได้เลยครับ"
            ),
            "general_inquiry": (
                "ขอบคุณสำหรับข้อความครับ "
                "รบกวนแจ้งรายละเอียดเพิ่มเติม "
                "เพื่อให้ช่วยตอบคำถามได้ตรงจุดครับ"
            )
        }

        return replies[intent]

    def _summary(self, content: str) -> str:
        words = content.split()

        if len(words) <= 30:
            return content

        return " ".join(words[:30]) + "..."

    def _translation(
        self,
        content: str,
        language: str
    ) -> str:
        return (
            f"[Translation to {language}] "
            f"{content}"
        )

    def _priority(self, content: str) -> str:
        urgent_words = [
            "ด่วน",
            "urgent",
            "asap",
            "ฉุกเฉิน",
            "สำคัญมาก"
        ]

        text = content.lower()

        for word in urgent_words:
            if word in text:
                return "high"

        return "normal"

    def process_conversation(
        self,
        task: AITask,
        messages: list,
        language: str = "th"
    ) -> dict:

        if not messages:
            raise ValueError("Conversation is empty")

        conversation_text = "\n".join(
            f"{message['sender']}: {message['content']}"
            for message in messages
        )

        inbound_messages = [
            message for message in messages
            if message.get("direction") == "inbound"
        ]

        if task == "reply" and inbound_messages:
            target_content = "\n".join(
                message["content"]
                for message in inbound_messages
            )
        else:
            target_content = conversation_text

        result = self.process(
            task=task,
            content=target_content,
            language=language
        )

        return {
            "engine": self.name,
            "version": self.version,
            "task": task,
            "message_count": len(messages),
            "intent": (
                self.detect_intent(target_content)
                if task == "reply"
                else None
            ),
            "context": conversation_text,
            "result": result["result"]
        }


ai_engine = AIEngine()

