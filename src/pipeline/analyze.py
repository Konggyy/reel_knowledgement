"""
Análisis de contenido con LLM (Llama 3.3 70B vía OpenRouter).
Usa instructor para obtener output estructurado en Pydantic.
"""
import json
import instructor
from openai import OpenAI
from pydantic import BaseModel, Field

from src.config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, LLM_MODEL
from src.pipeline.transcribe import TranscriptionResult
from src.pipeline.metadata import PostMetadata


# --- Modelos de salida estructurada ---

class UrlInfo(BaseModel):
    url: str = Field(description="URL completa")
    description: str = Field(description="Breve descripción de qué es o para qué sirve")


class ExtractedKnowledge(BaseModel):
    title: str = Field(description="Título descriptivo y conciso de la nota (máx 10 palabras)")
    summary: str = Field(description="Resumen de 2-3 frases del contenido principal")
    key_points: list[str] = Field(description="Lista de puntos clave / takeaways del vídeo")
    urls: list[UrlInfo] = Field(default=[], description="URLs mencionadas con descripción de cada una")
    tools_mentioned: list[str] = Field(default=[], description="Herramientas, apps o servicios mencionados")
    tags: list[str] = Field(description="Tags relevantes para Obsidian (sin #, en minúscula)")
    category: str = Field(description="Categoría principal: tech, finanzas, productividad, diseño, marketing, salud, aprendizaje, otro")
    actionable_items: list[str] = Field(default=[], description="Acciones concretas que el usuario podría tomar")
    language: str = Field(default="es", description="Idioma principal del contenido (es, en, etc.)")


# --- Cliente LLM ---

def _get_client() -> instructor.Instructor:
    """Crea cliente instructor con OpenRouter."""
    openai_client = OpenAI(
        base_url=OPENROUTER_BASE_URL,
        api_key=OPENROUTER_API_KEY,
    )
    return instructor.from_openai(openai_client)


SYSTEM_PROMPT = """Eres un asistente experto en extraer conocimiento útil y accionable de transcripciones de vídeos de Instagram (Reels).

Tu trabajo es analizar la transcripción del audio y la descripción del post para extraer TODA la información valiosa de forma estructurada.

Reglas:
- El título debe ser descriptivo y conciso (máximo 10 palabras)
- El resumen debe capturar la esencia del vídeo en 2-3 frases
- Los puntos clave deben ser concretos y útiles, no genéricos
- Extrae TODAS las URLs mencionadas (en audio o descripción) con una descripción de qué son
- Identifica TODAS las herramientas, apps, páginas web o servicios mencionados
- Los tags deben ser específicos y útiles para buscar después
- Las acciones concretas deben ser pasos que el usuario puede seguir
- Si el contenido es superficial o no tiene valor real, indícalo honestamente
- Responde en el idioma principal del contenido"""


def analyze_content(
    transcription: TranscriptionResult | None,
    metadata: PostMetadata | None,
) -> ExtractedKnowledge | None:
    """
    Analiza transcripción + metadata y extrae conocimiento estructurado.
    """
    if not transcription and not metadata:
        print("[ANALYZE] ❌ No hay ni transcripción ni metadata para analizar")
        return None

    # Construir el prompt con la info disponible
    user_parts = []

    if transcription:
        user_parts.append(f"## Transcripción del audio\nIdioma detectado: {transcription.language}\n\n{transcription.full_text}")

    if metadata:
        user_parts.append(f"## Descripción del post de Instagram\nAutor: {metadata.uploader}\n\n{metadata.description}")

        if metadata.urls_in_description:
            user_parts.append(f"## URLs encontradas en la descripción\n" +
                            "\n".join(f"- {url}" for url in metadata.urls_in_description))

        if metadata.tags:
            user_parts.append(f"## Tags del post\n{', '.join(metadata.tags)}")

    user_message = "\n\n".join(user_parts)

    try:
        client = _get_client()

        result = client.chat.completions.create(
            model=LLM_MODEL,
            response_model=ExtractedKnowledge,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            max_retries=2,
        )

        print(f"[ANALYZE] ✅ Análisis completado: '{result.title}'")
        return result

    except Exception as e:
        print(f"[ANALYZE] ❌ Error en análisis LLM: {e}")
        return None


if __name__ == "__main__":
    # Test rápido con datos ficticios
    test_transcription = TranscriptionResult(
        full_text="Hoy os voy a enseñar una herramienta increíble que se llama Notion. Es gratis y podéis organizar toda vuestra vida con ella. Entrad en notion.so y cread una cuenta.",
        language="es",
        segments=[],
    )
    test_metadata = PostMetadata(
        instagram_id="test123",
        description="🔥 La mejor herramienta de productividad GRATIS #productividad #notion #organizacion https://notion.so",
        uploader="testuser",
        urls_in_description=["https://notion.so"],
        tags=["productividad", "notion", "organizacion"],
    )

    result = analyze_content(test_transcription, test_metadata)
    if result:
        print(json.dumps(result.model_dump(), indent=2, ensure_ascii=False))
