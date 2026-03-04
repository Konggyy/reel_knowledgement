"""
Generación de notas Markdown para Obsidian usando Jinja2.
"""
from pathlib import Path
from datetime import datetime
from jinja2 import Template

from src.pipeline.analyze import ExtractedKnowledge
from src.pipeline.metadata import PostMetadata
from src.config import OBSIDIAN_VAULT_PATH


# Template Jinja2 para la nota
NOTE_TEMPLATE = Template("""---
tags:
{%- for tag in knowledge.tags %}
  - {{ tag }}
{%- endfor %}
source: instagram
category: {{ knowledge.category }}
date: {{ date }}
{%- if metadata and metadata.original_url %}
instagram_url: {{ metadata.original_url }}
{%- endif %}
{%- if metadata and metadata.uploader %}
author: {{ metadata.uploader }}
{%- endif %}
---

# {{ knowledge.title }}

> {{ knowledge.summary }}

## Puntos clave
{% for point in knowledge.key_points -%}
- {{ point }}
{% endfor %}
{%- if knowledge.tools_mentioned %}
## Herramientas / Recursos mencionados
{% for tool in knowledge.tools_mentioned -%}
- **{{ tool }}**
{% endfor %}
{%- endif %}

{%- if knowledge.urls %}
## Enlaces
{% for url_info in knowledge.urls -%}
- [{{ url_info.description }}]({{ url_info.url }})
{% endfor %}
{%- endif %}

{%- if knowledge.actionable_items %}
## Acciones
{% for action in knowledge.actionable_items -%}
- [ ] {{ action }}
{% endfor %}
{%- endif %}

{%- if metadata and metadata.description %}
---
*Descripción original del post:*
> {{ metadata.description | replace('\\n', '\\n> ') }}
{%- endif %}
""")


def _sanitize_filename(name: str) -> str:
    """Limpia un string para usarlo como nombre de archivo."""
    # Quitar caracteres no válidos
    invalid = '<>:"/\\|?*'
    for char in invalid:
        name = name.replace(char, '')
    # Limitar longitud
    return name.strip()[:80]


def generate_note(
    knowledge: ExtractedKnowledge,
    metadata: PostMetadata | None = None,
    vault_path: Path | None = None,
) -> Path | None:
    """
    Genera una nota .md en el vault de Obsidian.
    Devuelve la ruta de la nota creada.
    """
    vault = vault_path or OBSIDIAN_VAULT_PATH

    # Crear subdirectorio por categoría
    category_dir = vault / knowledge.category
    category_dir.mkdir(parents=True, exist_ok=True)

    # Nombre del archivo: YYYY-MM-DD - Título.md
    date_str = datetime.now().strftime("%Y-%m-%d")
    if metadata and metadata.upload_date:
        try:
            date_str = datetime.strptime(metadata.upload_date, "%Y%m%d").strftime("%Y-%m-%d")
        except ValueError:
            pass

    filename = f"{date_str} - {_sanitize_filename(knowledge.title)}.md"
    note_path = category_dir / filename

    # Evitar sobrescribir
    if note_path.exists():
        counter = 1
        while note_path.exists():
            filename = f"{date_str} - {_sanitize_filename(knowledge.title)} ({counter}).md"
            note_path = category_dir / filename
            counter += 1

    try:
        # Renderizar template
        content = NOTE_TEMPLATE.render(
            knowledge=knowledge,
            metadata=metadata,
            date=date_str,
        )

        note_path.write_text(content, encoding='utf-8')
        print(f"[NOTE] ✅ Nota creada: {note_path.relative_to(vault)}")
        return note_path

    except Exception as e:
        print(f"[NOTE] ❌ Error generando nota: {e}")
        return None


if __name__ == "__main__":
    from src.pipeline.analyze import ExtractedKnowledge, UrlInfo

    test = ExtractedKnowledge(
        title="Notion - Herramienta de productividad gratuita",
        summary="Notion es una herramienta gratuita para organizar tu vida personal y profesional.",
        key_points=["Es completamente gratis", "Permite organizar notas, tareas y bases de datos"],
        urls=[UrlInfo(url="https://notion.so", description="Página oficial de Notion")],
        tools_mentioned=["Notion"],
        tags=["productividad", "herramientas", "gratis"],
        category="productividad",
        actionable_items=["Crear cuenta en notion.so", "Probar las plantillas gratuitas"],
        language="es",
    )

    path = generate_note(test)
    if path:
        print(f"\nContenido:\n{path.read_text()}")
