"""
Reel Knowledge — CLI principal
Orquesta todo el pipeline de extracción de conocimiento.

Uso:
    python main.py download    # Descarga reels guardados de IG (legacy)
    python main.py bot         # Inicia el Bot de Telegram para ingestar Reels
    python main.py process     # Procesa vídeos nuevos (audio → transcribe → analiza → nota)
    python main.py run         # Process completo
    python main.py search "query"  # Busca en las notas indexadas
    python main.py status      # Muestra estado de los vídeos en la DB
"""
import sys
import json
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()


def cmd_download():
    """Descarga reels guardados de Instagram."""
    console.print("\n[bold blue]📥 Fase: Descarga de Reels[/bold blue]\n")
    from src.utils.download_ig import main as download_main
    download_main()


def cmd_process():
    """Procesa vídeos nuevos: ingest → audio → transcribe → analyze → note."""
    console.print("\n[bold blue]⚙️  Fase: Procesamiento de Vídeos[/bold blue]\n")

    from src.config import DB_PATH, META_DIR
    from src.pipeline.ingest import ingest_videos
    from src.pipeline.audio import extract_audio
    from src.pipeline.transcribe import transcribe
    from src.pipeline.metadata import extract_metadata, find_info_json
    from src.pipeline.analyze import analyze_content
    from src.pipeline.note_generator import generate_note
    from src.pipeline.embeddings import add_to_index
    from src.utils.sqllite_helper import get_connection, update_status

    # 1. Ingest: detectar vídeos nuevos
    console.print("[bold]1/5 — Detectando vídeos nuevos...[/bold]")
    new_videos = ingest_videos()

    if not new_videos:
        console.print("[yellow]No hay vídeos nuevos por procesar.[/yellow]")
        return

    console.print(f"[green]Encontrados {len(new_videos)} vídeo(s) nuevos[/green]\n")

    conn = get_connection(str(DB_PATH))
    processed = 0
    errors = 0

    for video in new_videos:
        video_path = video["path"]
        file_hash = video["hash"]
        instagram_id = video["instagram_id"]

        console.print(f"\n[bold cyan]{'─' * 50}[/bold cyan]")
        console.print(f"[bold]Procesando: {video_path.name}[/bold]")

        # 2. Audio: extraer .wav
        console.print("[bold]2/5 — Extrayendo audio...[/bold]")
        wav_path = extract_audio(video_path)
        if not wav_path:
            console.print(f"[red]❌ No se pudo extraer audio de {video_path.name}[/red]")
            errors += 1
            continue

        # 3. Transcribir
        console.print("[bold]3/5 — Transcribiendo audio...[/bold]")
        transcription = transcribe(wav_path)
        if transcription:
            update_status(conn, file_hash, 'transcribed', transcription=transcription.full_text)
        else:
            console.print(f"[yellow]⚠️ No se pudo transcribir {video_path.name}[/yellow]")

        # 4. Metadata del post
        console.print("[bold]4/5 — Extrayendo metadata...[/bold]")
        info_json = find_info_json(video_path, META_DIR)
        metadata = extract_metadata(info_json) if info_json else None

        if not metadata:
            console.print("[yellow]⚠️ No se encontró .info.json, continuando solo con transcripción[/yellow]")

        # 5. Análisis IA
        if not transcription and not metadata:
            console.print(f"[red]❌ Sin transcripción ni metadata, saltando {video_path.name}[/red]")
            errors += 1
            continue

        console.print("[bold]5/5 — Analizando con IA...[/bold]")
        knowledge = analyze_content(transcription, metadata)
        if not knowledge:
            console.print(f"[red]❌ Falló el análisis IA de {video_path.name}[/red]")
            errors += 1
            continue

        update_status(conn, file_hash, 'analyzed', analysis_json=json.dumps(
            knowledge.model_dump(), ensure_ascii=False
        ))

        # 6. Generar nota
        note_path = generate_note(knowledge, metadata)
        if note_path:
            update_status(conn, file_hash, 'noted', note_path=str(note_path))

            # 7. Indexar embeddings
            add_to_index(note_path, knowledge.title, knowledge.summary, knowledge.tags)
            
            # 8. Limpiar archivos pesados (video y audio)
            try:
                if video_path.exists():
                    video_path.unlink()
                if wav_path.exists():
                    wav_path.unlink()
                console.print("[dim]🧹 Archivos de video y audio eliminados para ahorrar espacio.[/dim]")
            except Exception as e:
                console.print(f"[yellow]⚠️ No se pudieron eliminar los archivos temporales: {e}[/yellow]")
            
            processed += 1
        else:
            errors += 1

    conn.close()

    console.print(f"\n[bold green]✅ Completado: {processed} procesados, {errors} errores[/bold green]")


def cmd_run():
    """Pipeline completo: process."""
    console.print("\n[bold magenta]🚀 Pipeline completo[/bold magenta]\n")
    cmd_process()


def cmd_bot():
    """Inicia el bot de Telegram."""
    console.print("\n[bold blue]🤖 Fase: Bot de Telegram de Ingesta[/bold blue]\n")
    from src.utils.telegram_bot import run_bot
    run_bot()


def cmd_search(query: str):
    """Busca en las notas indexadas."""
    console.print(f"\n[bold blue]🔍 Buscando: '{query}'[/bold blue]\n")

    from src.pipeline.embeddings import search

    results = search(query)

    if not results:
        console.print("[yellow]No se encontraron resultados.[/yellow]")
        return

    table = Table(title=f"Resultados para '{query}'")
    table.add_column("Score", style="cyan", width=8)
    table.add_column("Título", style="bold")
    table.add_column("Resumen", style="dim")
    table.add_column("Ruta", style="green")

    for r in results:
        table.add_row(
            f"{r['score']:.3f}",
            r["title"],
            r["summary"][:80] + "...",
            str(Path(r["note_path"]).name),
        )

    console.print(table)


def cmd_status():
    """Muestra estado de los vídeos en la DB."""
    from src.config import DB_PATH
    from src.utils.sqllite_helper import get_connection

    conn = get_connection(str(DB_PATH))
    cur = conn.execute("SELECT filename, status, created_at, note_path FROM processed_files ORDER BY created_at DESC")
    rows = cur.fetchall()
    conn.close()

    if not rows:
        console.print("[yellow]No hay vídeos registrados.[/yellow]")
        return

    table = Table(title="Estado de vídeos procesados")
    table.add_column("Archivo", style="bold")
    table.add_column("Estado", style="cyan")
    table.add_column("Fecha", style="dim")
    table.add_column("Nota", style="green")

    status_emoji = {
        'downloaded': '📥',
        'transcribed': '🎙️',
        'analyzed': '🧠',
        'noted': '✅',
    }

    for row in rows:
        emoji = status_emoji.get(row['status'], '❓')
        note = Path(row['note_path']).name if row['note_path'] else '-'
        table.add_row(
            row['filename'],
            f"{emoji} {row['status']}",
            row['created_at'] or '-',
            note,
        )

    console.print(table)


def main():
    if len(sys.argv) < 2:
        console.print(__doc__)
        sys.exit(1)

    command = sys.argv[1].lower()

    commands = {
        'download': cmd_download,
        'bot': cmd_bot,
        'process': cmd_process,
        'run': cmd_run,
        'search': lambda: cmd_search(" ".join(sys.argv[2:])) if len(sys.argv) > 2 else console.print("[red]Uso: python main.py search 'tu búsqueda'[/red]"),
        'status': cmd_status,
    }

    if command in commands:
        commands[command]()
    else:
        console.print(f"[red]Comando desconocido: {command}[/red]")
        console.print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
