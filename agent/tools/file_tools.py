"""
File operation tools for the agent.
Provides read, write, edit, delete, and directory listing capabilities.
"""

import os
import difflib
from pathlib import Path
from typing import Optional
from langchain_core.tools import tool

from .fs_policy import resolve_within, PathNotAllowedError


@tool
def read_file(path: str) -> str:
    """
    Read the contents of a file at the given path.

    Args:
        path: Absolute or relative file path to read.

    Returns:
        The file contents as a string, or an error message.
    """
    try:
        file_path = resolve_within(path)
        if not file_path.exists():
            return f"❌ File not found: {path}"
        if not file_path.is_file():
            return f"❌ Path is not a file: {path}"

        # Limit file size to avoid context overflow
        size = file_path.stat().st_size
        if size > 500_000:  # 500KB limit
            return f"❌ File too large ({size} bytes). Maximum is 500KB. Consider reading specific line ranges."

        content = file_path.read_text(encoding="utf-8", errors="replace")
        lines = content.split("\n")
        line_count = len(lines)

        # Add line numbers for easier editing reference
        numbered = "\n".join(f"{i+1:4d} | {line}" for i, line in enumerate(lines))
        return f"📄 **{file_path.name}** ({line_count} lines, {size} bytes)\n\n```\n{numbered}\n```"
    except PathNotAllowedError as e:
        return f"❌ {e}"
    except PermissionError:
        return f"❌ Permission denied: {path}"
    except Exception as e:
        return f"❌ Error reading file: {e}"


@tool
def write_file(path: str, content: str, overwrite: bool = False) -> str:
    """
    Write content to a file. Creates the file and parent directories if needed.

    Args:
        path: File path to write to.
        content: Text content to write.
        overwrite: If True, overwrite existing files. If False, refuse to overwrite.

    Returns:
        Success message or error.
    """
    try:
        file_path = resolve_within(path)

        if file_path.exists() and not overwrite:
            return (
                f"⚠️ File already exists: {path}\n"
                f"Call write_file again with overwrite=True to overwrite it, "
                f"or use edit_file to modify specific sections."
            )

        # Create parent directories
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")

        size = len(content.encode("utf-8"))
        lines = content.count("\n") + 1
        return f"✅ Written {lines} lines ({size} bytes) to: {file_path}"
    except PathNotAllowedError as e:
        return f"❌ {e}"
    except PermissionError:
        return f"❌ Permission denied: {path}"
    except Exception as e:
        return f"❌ Error writing file: {e}"


@tool
def edit_file(path: str, old_string: str, new_string: str) -> str:
    """
    Edit a file by replacing an exact string with a new string.
    Shows a diff of the changes made.

    Args:
        path: File path to edit.
        old_string: Exact text to find and replace (must be unique in the file).
        new_string: Text to replace it with.

    Returns:
        Diff of changes made, or an error message.
    """
    try:
        file_path = resolve_within(path)

        if not file_path.exists():
            return f"❌ File not found: {path}"
        if not file_path.is_file():
            return f"❌ Path is not a file: {path}"

        original = file_path.read_text(encoding="utf-8", errors="replace")

        count = original.count(old_string)
        if count == 0:
            return (
                f"❌ Could not find the specified text in {path}.\n"
                f"The old_string must match exactly (including whitespace/indentation).\n"
                f"Tip: Use read_file first to see the exact content."
            )
        if count > 1:
            return (
                f"❌ Found {count} occurrences of the search text in {path}.\n"
                f"old_string must be unique. Add more surrounding context to make it unique."
            )

        modified = original.replace(old_string, new_string, 1)
        file_path.write_text(modified, encoding="utf-8")

        # Generate a human-readable diff
        old_lines = original.splitlines(keepends=True)
        new_lines = modified.splitlines(keepends=True)
        diff = difflib.unified_diff(
            old_lines, new_lines,
            fromfile=f"a/{file_path.name}",
            tofile=f"b/{file_path.name}",
            n=3
        )
        diff_text = "".join(diff)

        if diff_text:
            return f"✅ Edit applied to {file_path.name}\n\n```diff\n{diff_text}\n```"
        return f"✅ No changes needed (old_string equals new_string)."
    except PathNotAllowedError as e:
        return f"❌ {e}"
    except PermissionError:
        return f"❌ Permission denied: {path}"
    except Exception as e:
        return f"❌ Error editing file: {e}"


@tool
def delete_file(path: str) -> str:
    """
    Delete a file at the given path.

    Args:
        path: File path to delete.

    Returns:
        Success message or error.
    """
    try:
        file_path = resolve_within(path)

        if not file_path.exists():
            return f"❌ File not found: {path}"
        if file_path.is_dir():
            return f"❌ Path is a directory, not a file: {path}. Use a directory removal command instead."

        file_path.unlink()
        return f"🗑️ Deleted: {file_path}"
    except PathNotAllowedError as e:
        return f"❌ {e}"
    except PermissionError:
        return f"❌ Permission denied: {path}"
    except Exception as e:
        return f"❌ Error deleting file: {e}"


@tool
def list_directory(path: str = ".", pattern: Optional[str] = None) -> str:
    """
    List files and directories at the given path.

    Args:
        path: Directory path to list. Defaults to current directory.
        pattern: Optional glob pattern to filter results (e.g. '*.py', '**/*.md').

    Returns:
        Formatted directory listing.
    """
    try:
        dir_path = resolve_within(path)

        if not dir_path.exists():
            return f"❌ Directory not found: {path}"
        if not dir_path.is_dir():
            return f"❌ Path is not a directory: {path}"

        if pattern:
            items = sorted(dir_path.glob(pattern))
        else:
            items = sorted(dir_path.iterdir())

        if not items:
            return f"📁 Empty directory: {dir_path}"

        lines = [f"📁 **{dir_path}**", ""]
        dirs = []
        files = []

        for item in items:
            if item.is_dir():
                dirs.append(item)
            else:
                files.append(item)

        for d in dirs:
            lines.append(f"  📂 {d.name}/")

        for f in files:
            size = f.stat().st_size
            if size < 1024:
                size_str = f"{size}B"
            elif size < 1024 * 1024:
                size_str = f"{size/1024:.1f}KB"
            else:
                size_str = f"{size/1024/1024:.1f}MB"
            lines.append(f"  📄 {f.name} ({size_str})")

        lines.append("")
        lines.append(f"Total: {len(dirs)} dirs, {len(files)} files")
        return "\n".join(lines)
    except PathNotAllowedError as e:
        return f"❌ {e}"
    except PermissionError:
        return f"❌ Permission denied: {path}"
    except Exception as e:
        return f"❌ Error listing directory: {e}"


# Export all file tools as a list for easy registration
FILE_TOOLS = [read_file, write_file, edit_file, delete_file, list_directory]
