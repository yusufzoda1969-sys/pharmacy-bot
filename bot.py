import asyncio
import json
import os
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from google import genai
from google.genai import types
from playwright.async_api import async_playwright

TG_TOKEN = os.getenv("TG_TOKEN")
GEMINI_KEY = os.getenv("GEMINI_KEY")
ADMIN_LOGIN = os.getenv("ADMIN_LOGIN")
ADMIN_PASS = os.getenv("ADMIN_PASS")

bot = Bot(token=TG_TOKEN)
dp = Dispatcher()
ai = genai.Client(api_key=GEMINI_KEY)

PROMPT = """
Верни СТРОГО JSON без markdown:
{
  "name": "Название (РУ) с дозировкой и фасовкой",
  "description": "Описание (РУ) 2-3 предложения",
  "indications": "Показания и применение (РУ)",
  "composition": "Состав",
  "storage": "Условия хранения",
  "inn": "МНН",
  "manufacturer": "Производитель",
  "country": "Страна",
  "form": "Форма выпуска",
  "dosage": "Дозировка",
  "pack_qty": "В упаковке",
  "sku": "Артикул или номер серии",
  "barcode": "Штрихкод (если есть)",
  "is_rx": true
}
"""

async def fill_admin(data: dict, image_path: str):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        await page.goto("https://dorukhonagarant.tj", timeout=60000)
        await page.fill('input[type="email"], input[type="text"]', ADMIN_LOGIN)
        await page.fill('input[type="password"]', ADMIN_PASS)
        await page.click('button[type="submit"]')
        await page.wait_for_timeout(3000)

        await page.goto("https://dorukhonagarant.tj", timeout=60000)
        await page.wait_for_selector('input', timeout=20000)

        async def fill_field(label: str, val: str):
            if not val:
                return
            try:
                el = page.locator(f'label:has-text("{label}")').locator('..').locator('input, textarea').first
                await el.fill(str(val))
            except Exception:
                pass

        await fill_field("Название (РУ)", data.get("name", ""))
        await fill_field("Описание (РУ)", data.get("description", ""))
        await fill_field("Показания и применение (РУ)", data.get("indications", ""))
        await fill_field("Состав", data.get("composition", ""))
        await fill_field("Условия хранения", data.get("storage", ""))
        await fill_field("МНН", data.get("inn", ""))
        await fill_field("Производитель", data.get("manufacturer", ""))
        await fill_field("Страна", data.get("country", ""))
        await fill_field("Форма выпуска", data.get("form", ""))
        await fill_field("Дозировка", data.get("dosage", ""))
        await fill_field("В упаковке", data.get("pack_qty", ""))
        await fill_field("SKU", data.get("sku", ""))
        await fill_field("Штрихкод", data.get("barcode", ""))

        if data.get("is_rx"):
            try:
                await page.locator('label:has-text("По рецепту")').click()
            except Exception:
                pass

        try:
            await page.locator('button:has-text("Фото"), [role="tab"]:has-text("Фото")').click()
            await page.set_input_files('input[type="file"]', image_path)
        except Exception:
            pass

        await page.locator('button:has-text("Сохранить"), button:has-text("Создать")').first.click()
        await page.wait_for_timeout(3000)
        await browser.close()

@dp.message(F.photo)
async def handle_photo(message: Message):
    msg = await message.answer("⏳ Заполняю карточку на сайте...")
    photo = message.photo[-1]
    path = f"/tmp/{photo.file_id}.jpg"
    await bot.download(photo, destination=path)

    try:
        with open(path, "rb") as f:
            img = f.read()

        res = ai.models.generate_content(
            model="gemini-2.5-flash",
            contents=[types.Part.from_bytes(data=img, mime_type="image/jpeg"), PROMPT]
        )
        raw = res.text.strip().removeprefix("```json").removesuffix("```").strip()
        data = json.loads(raw)

        await fill_admin(data, path)
        await msg.edit_text(f"✅ Готово: **{data.get('name')}** (SKU: `{data.get('sku')}`)", parse_mode="Markdown")
    except Exception as e:
        await msg.edit_text(f"❌ Ошибка: {e}")
    finally:
        if os.path.exists(path):
            os.remove(path)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
  
