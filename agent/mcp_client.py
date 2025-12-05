"""MCP Client Wrapper"""
import sys
import os
import asyncio
import json
import logging

logger = logging.getLogger(__name__)


class MCPClientWrapper:
    """Wrapper for MCP client connection with Simple JSON-RPC servers"""

    def __init__(self, server_name: str, script_path: str):
        self.server_name = server_name
        self.script_path = script_path
        self.process = None
        self.reader = None
        self.writer = None
        self.connected = False

    async def connect(self):
        """Start MCP server process and wait for ready signal"""
        try:
            logger.info(f"🔌 Starting {self.server_name}...")

            # Get root directory
            root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            logger.info(f"📁 Working directory: {root_dir}")

            # Set UTF-8 encoding
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            env['PYTHONUTF8'] = '1'

            # Start server process
            self.process = await asyncio.create_subprocess_exec(
                sys.executable,
                self.script_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=root_dir,
                env=env
            )

            self.reader = self.process.stdout
            self.writer = self.process.stdin

            logger.info(f"⏳ Waiting for {self.server_name} ready signal...")

            # Read multiple lines, find {"status": "ready"}
            max_attempts = 10
            for attempt in range(max_attempts):
                ready_line = await asyncio.wait_for(
                    self.reader.readline(),
                    timeout=10.0
                )

                if not ready_line:
                    stderr = await self.process.stderr.read()
                    stderr_text = stderr.decode('utf-8', errors='replace')
                    logger.error(f"❌ {self.server_name} died immediately")
                    logger.error(f"Server stderr:\n{stderr_text}")
                    return False

                ready_text = ready_line.decode('utf-8', errors='replace').strip()

                if not ready_text:
                    continue

                logger.info(f"📥 Received from {self.server_name}: {ready_text}")

                try:
                    ready_msg = json.loads(ready_text)
                    if ready_msg.get('status') == 'ready':
                        self.connected = True
                        logger.info(f"✅ {self.server_name} ready (PID: {self.process.pid})")
                        return True
                except json.JSONDecodeError:
                    logger.debug(f"Skipping non-JSON line: {ready_text[:100]}")
                    continue

            logger.error(f"❌ {self.server_name} didn't send ready signal after {max_attempts} lines")
            return False

        except asyncio.TimeoutError:
            logger.error(f"❌ {self.server_name} timeout waiting for ready signal")
            if self.process:
                stderr = await self.process.stderr.read()
                stderr_text = stderr.decode('utf-8', errors='replace')
                logger.error(f"Server stderr:\n{stderr_text}")
            return False
        except Exception as e:
            logger.error(f"❌ Error connecting to {self.server_name}: {e}")
            import traceback
            traceback.print_exc()
            if self.process:
                try:
                    stderr = await self.process.stderr.read()
                    stderr_text = stderr.decode('utf-8', errors='replace')
                    logger.error(f"Server stderr:\n{stderr_text}")
                except:
                    pass
            return False

    async def call_tool(self, tool_name: str, arguments: dict) -> dict:
        """Call tool via JSON-RPC"""
        try:
            if not self.connected:
                return {"error": f"{self.server_name} not connected"}

            request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments
                }
            }

            request_json = json.dumps(request) + "\n"
            self.writer.write(request_json.encode('utf-8'))
            await self.writer.drain()

            response_line = await asyncio.wait_for(
                self.reader.readline(),
                timeout=30.0
            )

            if not response_line:
                return {"error": "Connection lost - server closed"}

            response = json.loads(response_line.decode('utf-8'))

            if "result" in response:
                return response["result"]
            elif "error" in response:
                return {"error": response["error"]}
            else:
                return {"error": "Invalid response from MCP server"}

        except asyncio.TimeoutError:
            logger.error(f"⏱️ Timeout calling {self.server_name}/{tool_name}")
            return {"error": "Timeout"}
        except Exception as e:
            logger.error(f"❌ Error calling {self.server_name}/{tool_name}: {e}")
            return {"error": str(e)}

    async def disconnect(self):
        """Disconnect and cleanup"""
        if self.process and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except asyncio.TimeoutError:
                self.process.kill()
                await self.process.wait()
            logger.info(f"🛑 {self.server_name} disconnected")


class MCPManager:
    """Manager for multiple MCP clients"""

    def __init__(self):
        self.clients = {}

    async def initialize(self, servers: dict):
        """Initialize all MCP clients"""
        logger.info("🔌 Initializing MCP clients...")

        for name, script in servers.items():
            client = MCPClientWrapper(name, script)
            success = await client.connect()

            if not success:
                logger.error(f"❌ Failed to initialize {name}")
                return False

            self.clients[name] = client

        logger.info("✅ All MCP clients initialized")
        return True

    async def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> dict:
        """Call MCP tool"""
        client = self.clients.get(server_name)
        if not client:
            return {"error": f"MCP client '{server_name}' not found"}

        logger.info(f"🔧 Calling {server_name}/{tool_name}")
        result = await client.call_tool(tool_name, arguments)
        return result

    async def cleanup(self):
        """Cleanup all MCP clients"""
        logger.info("🧹 Cleaning up MCP clients...")
        for name, client in self.clients.items():
            await client.disconnect()
