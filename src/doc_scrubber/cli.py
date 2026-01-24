"""CLI entry point for doc_scrubber."""

from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.syntax import Syntax

from .config import Config, set_config, get_config
from .mapping import MappingDict, get_mapping, reset_mapping
from .tracking import get_tracker
from .scrubber import Scrubber
from .processors.utils import (
    get_processor_for_file,
    is_supported_file,
    get_supported_extensions,
)
from .processors.office import repackage_office_document

console = Console()


@click.group()
@click.option(
    "--data-dir",
    type=click.Path(path_type=Path),
    help="Directory for data files (mappings, tracking).",
)
@click.pass_context
def main(ctx: click.Context, data_dir: Path | None) -> None:
    """Document Scrubber - Remove sensitive information from documents."""
    ctx.ensure_object(dict)
    if data_dir:
        set_config(Config(data_dir))


# ============================================================================
# Scrub Command
# ============================================================================


@main.command()
@click.argument("input_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    required=True,
    help="Output directory for scrubbed files.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview what would be scrubbed without writing files.",
)
@click.option(
    "--values",
    type=str,
    help="Comma-separated values to scrub.",
)
@click.option(
    "--values-file",
    type=click.Path(exists=True, path_type=Path),
    help="File with values to scrub (one per line).",
)
@click.option(
    "-r",
    "--recursive",
    is_flag=True,
    help="Process directories recursively.",
)
@click.option(
    "--no-prompt",
    is_flag=True,
    help="Skip interactive prompts.",
)
@click.option(
    "--repackage",
    is_flag=True,
    help="Repackage Office documents (.docx, .xlsx, .pptx) after scrubbing.",
)
def scrub(
    input_path: Path,
    output: Path,
    dry_run: bool,
    values: str | None,
    values_file: Path | None,
    recursive: bool,
    no_prompt: bool,
    repackage: bool,
) -> None:
    """Scrub sensitive information from documents.

    INPUT_PATH can be a file or directory.
    """
    # Collect user values
    user_values: list[str] = []
    if values:
        user_values.extend([v.strip() for v in values.split(",") if v.strip()])
    if values_file:
        with open(values_file, "r", encoding="utf-8") as f:
            user_values.extend([line.strip() for line in f if line.strip()])

    # Interactive prompts
    if not no_prompt and not dry_run:
        console.print(
            "\n[bold]Interactive Mode[/bold] - Enter values to scrub (or press Enter to skip)"
        )

        client_names = click.prompt(
            "Client names/abbreviations (comma-separated)",
            default="",
            show_default=False,
        )
        if client_names:
            user_values.extend([v.strip() for v in client_names.split(",") if v.strip()])

        person_names = click.prompt(
            "Person names (comma-separated)",
            default="",
            show_default=False,
        )
        if person_names:
            user_values.extend([v.strip() for v in person_names.split(",") if v.strip()])

    # Collect files to process
    files_to_process: list[Path] = []
    if input_path.is_file():
        if is_supported_file(input_path):
            files_to_process.append(input_path)
        else:
            console.print(
                f"[red]Unsupported file type:[/red] {input_path.suffix}\n"
                f"Supported: {', '.join(get_supported_extensions())}"
            )
            return
    else:
        # Directory
        pattern = "**/*" if recursive else "*"
        for file_path in input_path.glob(pattern):
            if file_path.is_file() and is_supported_file(file_path):
                files_to_process.append(file_path)

    if not files_to_process:
        console.print("[yellow]No supported files found to process.[/yellow]")
        return

    console.print(f"\nFound [bold]{len(files_to_process)}[/bold] file(s) to process")
    if user_values:
        console.print(f"User values to scrub: {user_values}")

    if dry_run:
        console.print("[yellow]DRY RUN - No files will be modified[/yellow]\n")

    # Process files
    tracker = get_tracker()
    scrubber = Scrubber()
    total_replacements = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Processing files...", total=len(files_to_process))

        for file_path in files_to_process:
            progress.update(task, description=f"Processing {file_path.name}...")

            processor = get_processor_for_file(file_path)
            if not processor:
                continue

            # Set the scrubber
            processor.scrubber = scrubber

            # Determine output path
            if output.suffix:
                # Single file output
                out_path = output
            else:
                # Directory output
                out_path = output / file_path.name

            result = processor.process(file_path, out_path, user_values, dry_run)

            if result.success:
                replacement_count = sum(
                    len(r.replacements) for r in (result.scrub_results or [])
                )
                total_replacements += replacement_count

                # Repackage Office documents if requested
                repackaged_path = None
                if repackage and not dry_run and result.doc_type in ("docx", "xlsx", "pptx"):
                    success, repackaged_path, error = repackage_office_document(
                        result.output_path,
                        original_name=file_path.stem,
                        extension=file_path.suffix,
                    )
                    if not success:
                        console.print(f"  [yellow]⚠[/yellow] Repackage failed: {error}")

                if not dry_run:
                    tracker.record(
                        result.source_path,
                        repackaged_path or result.output_path,
                        result.doc_type,
                    )

                if replacement_count > 0:
                    output_display = repackaged_path or result.output_path
                    console.print(
                        f"  [green]✓[/green] {file_path.name} → "
                        f"{output_display} ({replacement_count} replacements)"
                    )
                else:
                    console.print(
                        f"  [dim]○[/dim] {file_path.name} (no sensitive data found)"
                    )

                # Show preview of replacements in dry-run mode
                if dry_run and result.scrub_results:
                    for sr in result.scrub_results:
                        for orig, repl in sr.replacements[:5]:  # Show first 5
                            console.print(f"      {orig} → {repl}")
                        if len(sr.replacements) > 5:
                            console.print(
                                f"      ... and {len(sr.replacements) - 5} more"
                            )
            else:
                console.print(f"  [red]✗[/red] {file_path.name}: {result.error}")

            progress.advance(task)

    console.print(f"\n[bold]Total replacements:[/bold] {total_replacements}")
    if not dry_run:
        console.print(f"[bold]Mappings file:[/bold] {get_config().mappings_path}")


# ============================================================================
# Mapping Commands
# ============================================================================


@main.group()
def mapping() -> None:
    """Manage the scrubbing dictionary."""
    pass


@mapping.command("list")
@click.option("--limit", "-n", type=int, default=50, help="Number of entries to show.")
@click.option("--offset", type=int, default=0, help="Starting offset.")
def mapping_list(limit: int, offset: int) -> None:
    """List all mappings."""
    mapping_dict = get_mapping()

    if len(mapping_dict) == 0:
        console.print("[yellow]No mappings found.[/yellow]")
        return

    table = Table(title=f"Mappings ({len(mapping_dict)} total)")
    table.add_column("Original", style="cyan")
    table.add_column("Scrubbed", style="green")

    items = list(mapping_dict.items())
    for key, value in items[offset : offset + limit]:
        table.add_row(key, value)

    console.print(table)

    if offset + limit < len(items):
        console.print(
            f"\n[dim]Showing {offset + 1}-{min(offset + limit, len(items))} of {len(items)}. "
            f"Use --offset {offset + limit} to see more.[/dim]"
        )


@mapping.command("search")
@click.argument("query")
def mapping_search(query: str) -> None:
    """Search mappings for a query."""
    mapping_dict = get_mapping()
    results = mapping_dict.search(query)

    if not results:
        console.print(f"[yellow]No mappings found matching '{query}'[/yellow]")
        return

    table = Table(title=f"Search results for '{query}' ({len(results)} found)")
    table.add_column("Original", style="cyan")
    table.add_column("Scrubbed", style="green")

    for key, value in results:
        table.add_row(key, value)

    console.print(table)


@mapping.command("add")
@click.argument("key")
@click.argument("value")
def mapping_add(key: str, value: str) -> None:
    """Add a mapping (key=original, value=scrubbed replacement)."""
    mapping_dict = get_mapping()

    if key.lower() in mapping_dict:
        console.print(
            f"[yellow]Warning: Key '{key}' already exists. Overwriting.[/yellow]"
        )

    mapping_dict.add(key, value)
    console.print(f"[green]Added:[/green] {key} → {mapping_dict.get(key)}")


@mapping.command("delete")
@click.argument("key")
@click.confirmation_option(prompt="Are you sure you want to delete this mapping?")
def mapping_delete(key: str) -> None:
    """Delete a mapping by key."""
    mapping_dict = get_mapping()

    if mapping_dict.delete(key):
        console.print(f"[green]Deleted mapping for '{key}'[/green]")
    else:
        console.print(f"[red]Mapping '{key}' not found[/red]")


@mapping.command("export")
@click.argument("file_path", type=click.Path(path_type=Path))
def mapping_export(file_path: Path) -> None:
    """Export mappings to a file."""
    mapping_dict = get_mapping()
    mapping_dict.export_to_file(file_path)
    console.print(f"[green]Exported {len(mapping_dict)} mappings to {file_path}[/green]")


@mapping.command("import")
@click.argument("file_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--overwrite", is_flag=True, help="Overwrite existing mappings with same key."
)
def mapping_import(file_path: Path, overwrite: bool) -> None:
    """Import mappings from a file."""
    mapping_dict = get_mapping()
    count = mapping_dict.import_from_file(file_path, overwrite)
    console.print(f"[green]Imported {count} mappings from {file_path}[/green]")


# ============================================================================
# Status/History Commands
# ============================================================================


@main.command()
@click.argument("file_path", type=click.Path(exists=True, path_type=Path))
def status(file_path: Path) -> None:
    """Check if a file has been processed."""
    tracker = get_tracker()
    info = tracker.get_status(file_path)

    if info:
        console.print(Panel.fit(
            f"[bold]Status:[/bold] [green]{info['status']}[/green]\n"
            f"[bold]Type:[/bold] {info['type']}\n"
            f"[bold]Processed:[/bold] {info['scrubbed_at']}\n"
            f"[bold]Output:[/bold] {info['output_path']}",
            title=str(file_path),
        ))
    else:
        console.print(f"[yellow]File has not been processed:[/yellow] {file_path}")


@main.command()
@click.option("--limit", "-n", type=int, default=20, help="Number of entries to show.")
def history(limit: int) -> None:
    """Show processing history."""
    tracker = get_tracker()
    items = tracker.history(limit)

    if not items:
        console.print("[yellow]No processing history found.[/yellow]")
        return

    table = Table(title=f"Processing History (last {len(items)})")
    table.add_column("Source", style="cyan", no_wrap=True)
    table.add_column("Type", style="dim")
    table.add_column("Status", style="green")
    table.add_column("Processed At")

    for source_path, info in items:
        # Truncate long paths
        display_path = source_path
        if len(display_path) > 50:
            display_path = "..." + display_path[-47:]

        table.add_row(
            display_path,
            info["type"],
            info["status"],
            info["scrubbed_at"][:19],  # Truncate timestamp
        )

    console.print(table)


# ============================================================================
# Headers Command (show sensitive column headers)
# ============================================================================


@main.command()
def headers() -> None:
    """List column headers that trigger automatic scrubbing.

    When a table column has one of these headers, all values in that column
    will be automatically scrubbed.
    """
    from .table_detector import SENSITIVE_HEADERS

    table = Table(title="Sensitive Column Headers (auto-detected)")
    table.add_column("#", style="dim", width=4)
    table.add_column("Header Pattern", style="cyan")

    for i, header in enumerate(SENSITIVE_HEADERS, 1):
        table.add_row(str(i), header)

    console.print(table)
    console.print(
        f"\n[dim]Total: {len(SENSITIVE_HEADERS)} patterns. "
        f"Matching is case-insensitive and allows underscores/hyphens for spaces.[/dim]"
    )


# ============================================================================
# Reconstitute Command
# ============================================================================


@main.command()
@click.argument("folder_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    help="Output file path. Default: scrubbed_<original_name>.<ext> next to folder.",
)
@click.option(
    "--extension",
    type=click.Choice([".docx", ".xlsx", ".pptx"]),
    help="Force file type (auto-detected if not specified).",
)
@click.option(
    "--original-name",
    type=str,
    help="Original filename (without extension) for naming output.",
)
def reconstitute(
    folder_path: Path,
    output: Path | None,
    extension: str | None,
    original_name: str | None,
) -> None:
    """Repackage an extracted Office document folder back into a file.

    FOLDER_PATH is the extracted folder containing the Office document contents
    (e.g., the folder created by 'doc-scrubber scrub' for .docx/.xlsx/.pptx files).

    The output file will be named 'scrubbed_<original_name>.<ext>' by default.
    """
    success, out_path, error = repackage_office_document(
        folder_path,
        output_path=output,
        original_name=original_name,
        extension=extension,
    )

    if success:
        console.print(f"[green]✓[/green] Reconstituted: {out_path}")
    else:
        console.print(f"[red]✗[/red] Failed to reconstitute: {error}")


if __name__ == "__main__":
    main()
