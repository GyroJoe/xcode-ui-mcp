"""
Xcode Client - Handles communication with Xcode via AppleScript
"""

import asyncio


class XcodeClient:
    """Client for interacting with Xcode via AppleScript."""
    
    async def _run_applescript(self, script: str) -> str:
        """Run an AppleScript command and return the output."""
        proc = await asyncio.create_subprocess_exec(
            'osascript', '-e', script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await proc.communicate()
        
        if proc.returncode != 0:
            raise RuntimeError(f"AppleScript error: {stderr.decode()}")
        
        return stdout.decode().strip()
    
    async def list_schemes(self) -> list[str]:
        """Get all available schemes in the active workspace."""
        script = '''
        tell application "Xcode"
            tell active workspace document
                set schemeNames to name of every scheme
                return schemeNames
            end tell
        end tell
        '''
        result = await self._run_applescript(script)
        # AppleScript returns comma-separated list
        return [s.strip() for s in result.split(',')]
    
    async def get_active_scheme(self) -> str:
        """Get the currently active scheme."""
        script = '''
        tell application "Xcode"
            tell active workspace document
                return name of active scheme
            end tell
        end tell
        '''
        return await self._run_applescript(script)
    
    async def set_active_scheme(self, scheme_name: str) -> str:
        """Set the active scheme."""
        script = f'''
        tell application "Xcode"
            tell active workspace document
                set active scheme to scheme "{scheme_name}"
                return name of active scheme
            end tell
        end tell
        '''
        return await self._run_applescript(script)
    
    async def build_scheme(self) -> str:
        """Trigger a build of the current scheme."""
        script = '''
        tell application "Xcode"
            tell active workspace document
                set buildResult to build
                return id of buildResult
            end tell
        end tell
        '''
        return await self._run_applescript(script)
    
    async def get_build_status(self, build_id: str) -> dict:
        """Get the status of a build by its ID."""
        script = f'''
        tell application "Xcode"
            tell active workspace document
                tell scheme action result id "{build_id}"
                    return {{completed, status, count build errors, count build warnings}}
                end tell
            end tell
        end tell
        '''
        result = await self._run_applescript(script)
        parts = [p.strip() for p in result.split(',')]
        
        return {
            'completed': parts[0] == 'true',
            'status': parts[1],
            'errors': int(parts[2]),
            'warnings': int(parts[3])
        }
    
    async def get_build_errors(self, build_id: str, limit: int = 50, offset: int = 0) -> list[dict]:
        """Get detailed build error information for a specific build with pagination.
        
        Args:
            build_id: The build ID to query
            limit: Maximum number of errors to return
            offset: Number of errors to skip
        """
        # AppleScript uses 1-based indexing
        start_index = offset + 1
        end_index = offset + limit
        
        script = f'''
        tell application "Xcode"
            tell active workspace document
                tell scheme action result id "{build_id}"
                    set errorStrings to {{}}
                    set totalErrors to count build errors
                    set startIdx to {start_index}
                    set endIdx to {end_index}
                    
                    if endIdx > totalErrors then set endIdx to totalErrors
                    if startIdx > totalErrors then return ""
                    
                    repeat with i from startIdx to endIdx
                        tell build error i
                            set filePath to file path
                            set lineNum to starting line number
                            set colNum to starting column number
                            set msg to message
                            
                            if filePath is missing value then set filePath to "unknown"
                            if lineNum is missing value then set lineNum to 0
                            if colNum is missing value then set colNum to 0
                            
                            set errorStrings to errorStrings & {{filePath & "|||" & (lineNum as text) & "|||" & (colNum as text) & "|||" & msg}}
                        end tell
                    end repeat
                    set AppleScript's text item delimiters to "###"
                    set errorOutput to errorStrings as text
                    set AppleScript's text item delimiters to ""
                    return errorOutput
                end tell
            end tell
        end tell
        '''
        result = await self._run_applescript(script)
        
        if not result or result == '':
            return []
        
        # Parse the delimited error data
        error_strings = result.split('###')
        errors = []
        
        for error_str in error_strings:
            if not error_str.strip():
                continue
            parts = error_str.split('|||')
            if len(parts) >= 4:
                file_path = parts[0]
                line_num = parts[1]
                col_num = parts[2]
                message = '|||'.join(parts[3:])  # Rejoin in case message contains |||
                
                errors.append({
                    'file': file_path if file_path != 'unknown' else None,
                    'line': int(line_num) if line_num.isdigit() and line_num != '0' else None,
                    'column': int(col_num) if col_num.isdigit() and col_num != '0' else None,
                    'message': message
                })
        
        return errors
    
    async def get_build_warnings(self, build_id: str, limit: int = 50, offset: int = 0) -> list[dict]:
        """Get detailed build warning information for a specific build with pagination.
        
        Args:
            build_id: The build ID to query
            limit: Maximum number of warnings to return
            offset: Number of warnings to skip
        """
        # AppleScript uses 1-based indexing
        start_index = offset + 1
        end_index = offset + limit
        
        script = f'''
        tell application "Xcode"
            tell active workspace document
                tell scheme action result id "{build_id}"
                    set warningStrings to {{}}
                    set totalWarnings to count build warnings
                    set startIdx to {start_index}
                    set endIdx to {end_index}
                    
                    if endIdx > totalWarnings then set endIdx to totalWarnings
                    if startIdx > totalWarnings then return ""
                    
                    repeat with i from startIdx to endIdx
                        tell build warning i
                            set filePath to file path
                            set lineNum to starting line number
                            set colNum to starting column number
                            set msg to message
                            
                            if filePath is missing value then set filePath to "unknown"
                            if lineNum is missing value then set lineNum to 0
                            if colNum is missing value then set colNum to 0
                            
                            set warningStrings to warningStrings & {{filePath & "|||" & (lineNum as text) & "|||" & (colNum as text) & "|||" & msg}}
                        end tell
                    end repeat
                    set AppleScript's text item delimiters to "###"
                    set warningOutput to warningStrings as text
                    set AppleScript's text item delimiters to ""
                    return warningOutput
                end tell
            end tell
        end tell
        '''
        result = await self._run_applescript(script)
        
        if not result or result == '':
            return []
        
        # Parse the delimited warning data
        warning_strings = result.split('###')
        warnings = []
        
        for warning_str in warning_strings:
            if not warning_str.strip():
                continue
            parts = warning_str.split('|||')
            if len(parts) >= 4:
                file_path = parts[0]
                line_num = parts[1]
                col_num = parts[2]
                message = '|||'.join(parts[3:])  # Rejoin in case message contains |||
                
                warnings.append({
                    'file': file_path if file_path != 'unknown' else None,
                    'line': int(line_num) if line_num.isdigit() and line_num != '0' else None,
                    'column': int(col_num) if col_num.isdigit() and col_num != '0' else None,
                    'message': message
                })
        
        return warnings
