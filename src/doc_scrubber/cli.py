"""CLI entry point for doc_scrubber."""

from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel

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

# Default LLM model
DEFAULT_LLM_MODEL = "llama3.2"

# Default exclusions for LLM detection (company names to NOT scrub)
# Users can add their own company name to this set
DEFAULT_LLM_EXCLUSIONS: set[str] = set()


class ScrubCLI(click.Group):
    """Custom CLI group that treats unknown commands as file paths to scrub."""

    def parse_args(self, ctx, args):
        """Handle the case where the first arg is a file/folder path."""
        # If args exist and first arg looks like a path (not a known command)
        if args and args[0] not in self.commands and not args[0].startswith('-'):
            # Check if it's a valid path
            potential_path = Path(args[0])
            if potential_path.exists():
                # Insert 'process' command before the path
                args = ['process'] + list(args)
        return super().parse_args(ctx, args)


@click.group(cls=ScrubCLI, invoke_without_command=True)
@click.option(
    "--data-dir",
    type=click.Path(path_type=Path),
    help="Directory for data files (mappings, tracking). Default: ./data",
)
@click.pass_context
def main(ctx: click.Context, data_dir: Path | None) -> None:
    """Document Scrubber - Remove sensitive information from documents.

    Uses local AI (Ollama + llama3.2) to detect people names, company names,
    addresses, and other sensitive information.

    Usage:

        scrub document.xlsx              # Scrub a file

        scrub ./documents/               # Scrub a folder (recursive)

        scrub document.xlsx --dry-run    # Preview changes

        scrub dictionary list            # View dictionary

        scrub dictionary add "Name" "Fake"  # Add to dictionary
    """
    ctx.ensure_object(dict)
    if data_dir:
        set_config(Config(data_dir))

    # If no command was invoked, show help
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


# ============================================================================
# Main Scrub Command (renamed to 'process' internally, but invoked directly)
# ============================================================================


@main.command("process", hidden=True)
@click.argument("input_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    help="Output directory. Default: creates 'scrubbed/' folder next to source.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Preview what would be scrubbed without writing files. Shows proposed new dictionary entries.",
)
@click.option(
    "--no-repackage",
    is_flag=True,
    help="Don't repackage Office documents (keep as extracted folders).",
)
@click.option(
    "-x",
    "--exclude",
    multiple=True,
    help="Company/org names to exclude from scrubbing (can be used multiple times).",
)
@click.pass_context
def process_command(
    ctx: click.Context,
    input_path: Path,
    output: Path | None,
    dry_run: bool,
    no_repackage: bool,
    exclude: tuple[str, ...],
) -> None:
    """Scrub sensitive information from documents."""
    _do_scrub(input_path, output, dry_run, no_repackage, set(exclude))


def _do_scrub(
    input_path: Path,
    output: Path | None,
    dry_run: bool,
    no_repackage: bool,
    exclusions: set[str] | None = None,
) -> None:
    """Core scrub logic."""
    # Check Ollama availability
    from .llm_detector import check_ollama_available, check_model_available

    if not check_ollama_available():
        console.print(
            "[red]Error: Ollama is not running.[/red]\n\n"
            "To use the document scrubber, you need Ollama installed and running:\n"
            "  1. Install: brew install ollama\n"
            "  2. Start:   brew services start ollama\n"
            f"  3. Pull model: ollama pull {DEFAULT_LLM_MODEL}\n"
        )
        return

    if not check_model_available(DEFAULT_LLM_MODEL):
        console.print(
            f"[red]Error: Model '{DEFAULT_LLM_MODEL}' not available.[/red]\n\n"
            f"Pull the model with: ollama pull {DEFAULT_LLM_MODEL}\n"
        )
        return

    # Determine output directory
    if output is None:
        if input_path.is_file():
            output = input_path.parent / "scrubbed"
        else:
            output = input_path / "scrubbed"

    output.mkdir(parents=True, exist_ok=True)

    # Collect files to process (recurse if directory)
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
        # Directory - always recurse
        for file_path in input_path.rglob("*"):
            if file_path.is_file() and is_supported_file(file_path):
                # Skip files in output directory
                try:
                    file_path.relative_to(output)
                    continue  # Skip - it's in output dir
                except ValueError:
                    pass  # Not in output dir, include it
                files_to_process.append(file_path)

    if not files_to_process:
        console.print("[yellow]No supported files found to process.[/yellow]")
        return

    # Combine default exclusions with user-provided ones
    all_exclusions = DEFAULT_LLM_EXCLUSIONS.copy()
    if exclusions:
        all_exclusions.update(exclusions)

    console.print(f"\nFound [bold]{len(files_to_process)}[/bold] file(s) to process")
    console.print(f"Output directory: [cyan]{output}[/cyan]")
    console.print(f"Using LLM: [cyan]{DEFAULT_LLM_MODEL}[/cyan]")
    if all_exclusions:
        console.print(f"Exclusions: [dim]{', '.join(sorted(all_exclusions))}[/dim]")

    if dry_run:
        console.print("[yellow]DRY RUN - No files will be modified[/yellow]\n")

    # Initialize scrubber with LLM enabled
    tracker = get_tracker()

    scrubber = Scrubber(
        use_llm=True,
        llm_model=DEFAULT_LLM_MODEL,
        llm_exclusions=all_exclusions if all_exclusions else None,
    )

    total_replacements = 0
    all_new_mappings: list[tuple[str, str]] = []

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
            out_path = output / file_path.name

            result = processor.process(file_path, out_path, None, dry_run)

            if result.success:
                replacement_count = sum(
                    len(r.replacements) for r in (result.scrub_results or [])
                )
                total_replacements += replacement_count

                # Collect new mappings for dry-run display
                for sr in (result.scrub_results or []):
                    all_new_mappings.extend(sr.new_mappings)

                # Repackage Office documents (default behavior)
                repackaged_path = None
                if not no_repackage and not dry_run and result.doc_type in ("docx", "xlsx", "pptx"):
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
                        f"{output_display.name} ({replacement_count} replacements)"
                    )
                else:
                    console.print(
                        f"  [dim]○[/dim] {file_path.name} (no sensitive data found)"
                    )
            else:
                console.print(f"  [red]✗[/red] {file_path.name}: {result.error}")

            progress.advance(task)

    # Summary
    console.print(f"\n[bold]Total replacements:[/bold] {total_replacements}")

    if dry_run and all_new_mappings:
        console.print(f"\n[bold]Proposed new dictionary entries ({len(all_new_mappings)}):[/bold]")
        table = Table()
        table.add_column("Original", style="cyan")
        table.add_column("Scrubbed", style="green")

        # Deduplicate and show
        seen = set()
        for orig, repl in all_new_mappings:
            if orig.lower() not in seen:
                seen.add(orig.lower())
                table.add_row(orig, repl)

        console.print(table)
        console.print("\n[dim]Run without --dry-run to apply these changes.[/dim]")
    elif not dry_run:
        console.print(f"[bold]Mappings file:[/bold] {get_config().mappings_path}")


# ============================================================================
# Dictionary Commands
# ============================================================================


@main.group()
def dictionary() -> None:
    """Manage the scrubbing dictionary (view, search, add, delete mappings)."""
    pass


@dictionary.command("list")
@click.option("--limit", "-n", type=int, default=50, help="Number of entries to show.")
@click.option("--offset", type=int, default=0, help="Starting offset.")
def dictionary_list(limit: int, offset: int) -> None:
    """List all mappings in the dictionary."""
    mapping_dict = get_mapping()

    if len(mapping_dict) == 0:
        console.print("[yellow]No mappings found.[/yellow]")
        return

    table = Table(title=f"Scrub Dictionary ({len(mapping_dict)} total)")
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


@dictionary.command("search")
@click.argument("query")
def dictionary_search(query: str) -> None:
    """Search the dictionary for a query."""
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


@dictionary.command("add")
@click.argument("original")
@click.argument("scrubbed")
def dictionary_add(original: str, scrubbed: str) -> None:
    """Add a mapping to the dictionary.

    ORIGINAL is the sensitive value to find.
    SCRUBBED is the replacement value.
    """
    mapping_dict = get_mapping()

    if original.lower() in mapping_dict:
        console.print(
            f"[yellow]Warning: '{original}' already exists. Overwriting.[/yellow]"
        )

    mapping_dict.add(original, scrubbed)
    console.print(f"[green]Added:[/green] {original} → {mapping_dict.get(original)}")


@dictionary.command("delete")
@click.argument("original")
@click.confirmation_option(prompt="Are you sure you want to delete this mapping?")
def dictionary_delete(original: str) -> None:
    """Delete a mapping from the dictionary."""
    mapping_dict = get_mapping()

    if mapping_dict.delete(original):
        console.print(f"[green]Deleted mapping for '{original}'[/green]")
    else:
        console.print(f"[red]Mapping '{original}' not found[/red]")


@dictionary.command("export")
@click.argument("file_path", type=click.Path(path_type=Path))
def dictionary_export(file_path: Path) -> None:
    """Export the dictionary to a JSON file."""
    mapping_dict = get_mapping()
    mapping_dict.export_to_file(file_path)
    console.print(f"[green]Exported {len(mapping_dict)} mappings to {file_path}[/green]")


@dictionary.command("import")
@click.argument("file_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--overwrite", is_flag=True, help="Overwrite existing mappings with same key."
)
def dictionary_import(file_path: Path, overwrite: bool) -> None:
    """Import mappings from a JSON file."""
    mapping_dict = get_mapping()
    count = mapping_dict.import_from_file(file_path, overwrite)
    console.print(f"[green]Imported {count} mappings from {file_path}[/green]")


# ============================================================================
# Status Commands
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


if __name__ == "__main__":
    main()
