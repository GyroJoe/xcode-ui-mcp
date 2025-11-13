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
async def get_build_errors(build_id: str, max_errors: int = None) -> str:
    """Get detailed information about build errors from a specific build.
    
    Args:
        build_id: The build ID returned from build_scheme()
        max_errors: Maximum number of errors to return (optional)
    """
    errors = await xcode.get_build_errors(build_id, max_errors)
    
    if not errors:
        return "No build errors"
    
    error_text = f"Build Errors ({len(errors)}):\n\n"
    for error in errors:
        error_text += f"{error['file']}:{error['line']}:{error['column']}: error: {error['message']}\n"
    
    return error_text


@mcp.tool()
async def get_build_warnings(build_id: str, max_warnings: int = 20) -> str:
    """Get detailed information about build warnings from a specific build.
    
    Args:
        build_id: The build ID returned from build_scheme()
        max_warnings: Maximum number of warnings to return (default: 20)
    """
    warnings = await xcode.get_build_warnings(build_id, max_warnings)
    
    if not warnings:
        return "No build warnings"
    
    warning_text = f"Build Warnings (showing {len(warnings)}):\n\n"
    for warning in warnings:
        if warning['line']:
            warning_text += f"{warning['file']}:{warning['line']}:{warning['column']}: warning: {warning['message']}\n"
        else:
            warning_text += f"{warning['file']}: warning: {warning['message']}\n"
    
    return warning_text
