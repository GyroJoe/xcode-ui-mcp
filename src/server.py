"""
Xcode UI MCP - Provides Xcode UI integration via AppleScript
"""

import asyncio
from mcp.server.fastmcp import FastMCP, Context
from mcp.server.session import ServerSession
from xcode_client import XcodeClient

# Initialize the FastMCP server
mcp = FastMCP("xcode-server")

# Initialize Xcode client
xcode = XcodeClient()


@mcp.tool()
async def list_schemes() -> list[str]:
    """List all available Xcode schemes in the active workspace."""
    return await xcode.list_schemes()


@mcp.tool()
async def get_active_scheme() -> str:
    """Get the currently active Xcode scheme."""
    return await xcode.get_active_scheme()


@mcp.tool()
async def set_active_scheme(scheme_name: str) -> str:
    """Switch to a different Xcode scheme."""
    result = await xcode.set_active_scheme(scheme_name)
    return f"Active scheme set to: {result}"


@mcp.tool()
async def build_scheme(ctx: Context[ServerSession, None]) -> str:
    """Trigger a build of the current scheme in Xcode and monitor progress.
    
    Returns the build ID which should be used with get_build_status, get_build_errors, and get_build_warnings.
    """
    await ctx.info("Starting build...")
    
    # Start the build
    build_id = await xcode.build_scheme()
    await ctx.info(f"Build initiated with ID: {build_id}")
    
    # Poll for build status
    previous_status = None
    previous_error_count = 0
    previous_warning_count = 0
    
    while True:
        await asyncio.sleep(2)  # Poll every 2 seconds
        
        status = await xcode.get_build_status(build_id)
        
        # Report new errors as they occur
        if status['errors'] > previous_error_count:
            new_errors = status['errors'] - previous_error_count
            await ctx.warning(f"⚠️  {new_errors} new error(s) - total: {status['errors']}")
            previous_error_count = status['errors']
        
        # Report new warnings (only if significant change to avoid spam)
        if status['warnings'] > previous_warning_count + 10:
            await ctx.info(f"ℹ️  {status['warnings']} warnings so far...")
            previous_warning_count = status['warnings']
        
        # Report progress if status changed
        if status != previous_status:
            if status['completed']:
                if status['status'] == 'succeeded':
                    await ctx.info(f"✓ Build succeeded - {status['errors']} errors, {status['warnings']} warnings")
                else:
                    await ctx.warning(f"✗ Build {status['status']} - {status['errors']} errors, {status['warnings']} warnings")
                break
            else:
                status_text = status['status'].replace('_', ' ').title()
                await ctx.info(f"Building... ({status_text})")
            
            previous_status = status
    
    # Return final status with build ID
    if status['completed']:
        return f"Build ID: {build_id}\nBuild {status['status']}: {status['errors']} errors, {status['warnings']} warnings"
    else:
        return f"Build ID: {build_id}\nBuild status unknown"


@mcp.tool()
async def get_build_status(build_id: str) -> dict:
    """Get the status of a build by its ID (completed, status, error count, warning count).
    
    Args:
        build_id: The build ID returned from build_scheme()
    """
    return await xcode.get_build_status(build_id)


@mcp.tool()
async def get_build_errors(build_id: str, limit: int = 50, offset: int = 0) -> str:
    """Get detailed information about build errors from a specific build.
    
    Use limit and offset to paginate through large error lists:
    - First page: get_build_errors(build_id, limit=50, offset=0)
    - Second page: get_build_errors(build_id, limit=50, offset=50)
    - Third page: get_build_errors(build_id, limit=50, offset=100)
    
    Args:
        build_id: The build ID returned from build_scheme()
        limit: Maximum number of errors to return (default: 50)
        offset: Number of errors to skip (default: 0)
    """
    # Get total count first
    status = await xcode.get_build_status(build_id)
    total = status['errors']
    
    if total == 0:
        return "No build errors"
    
    # Fetch errors for this page
    errors = await xcode.get_build_errors(build_id, limit=limit, offset=offset)
    
    if not errors:
        return f"No errors at offset {offset} (total errors: {total})"
    
    error_text = f"Build Errors (showing {len(errors)} of {total}, offset {offset}):\n\n"
    for error in errors:
        error_text += f"{error['file']}:{error['line']}:{error['column']}: error: {error['message']}\n"
    
    if offset + len(errors) < total:
        remaining = total - (offset + len(errors))
        error_text += f"\n... {remaining} more errors available (use offset={offset + len(errors)})"
    
    return error_text


@mcp.tool()
async def get_build_warnings(build_id: str, limit: int = 50, offset: int = 0) -> str:
    """Get detailed information about build warnings from a specific build.
    
    Use limit and offset to paginate through large warning lists:
    - First page: get_build_warnings(build_id, limit=50, offset=0)
    - Second page: get_build_warnings(build_id, limit=50, offset=50)
    - Third page: get_build_warnings(build_id, limit=50, offset=100)
    
    Args:
        build_id: The build ID returned from build_scheme()
        limit: Maximum number of warnings to return (default: 50)
        offset: Number of warnings to skip (default: 0)
    """
    # Get total count first
    status = await xcode.get_build_status(build_id)
    total = status['warnings']
    
    if total == 0:
        return "No build warnings"
    
    # Fetch warnings for this page
    warnings = await xcode.get_build_warnings(build_id, limit=limit, offset=offset)
    
    if not warnings:
        return f"No warnings at offset {offset} (total warnings: {total})"
    
    warning_text = f"Build Warnings (showing {len(warnings)} of {total}, offset {offset}):\n\n"
    for warning in warnings:
        if warning['line']:
            warning_text += f"{warning['file']}:{warning['line']}:{warning['column']}: warning: {warning['message']}\n"
        else:
            warning_text += f"{warning['file']}: warning: {warning['message']}\n"
    
    if offset + len(warnings) < total:
        remaining = total - (offset + len(warnings))
        warning_text += f"\n... {remaining} more warnings available (use offset={offset + len(warnings)})"
    
    return warning_text
