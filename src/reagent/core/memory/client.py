"""
ByteRover Memory Client for ReAgent Sydney

This client integrates with the ByteRover MCP server to provide
cross-agent memory coordination for the ReAgent development stack.
"""

import asyncio
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
import aiohttp
import json
from urllib.parse import urljoin

from .schemas import (
    MemoryEntry, 
    MemoryCollection, 
    AgentContext, 
    MemorySearchQuery,
    MemorySearchResult,
    CrossAgentHandoff
)

logger = logging.getLogger(__name__)


class ByteRoverMemoryClient:
    """Client for ByteRover memory operations"""
    
    def __init__(
        self,
        base_url: str = "https://mcp.byterover.dev",
        workspace_key: str = "pk-br-7bfcb0b0-7284-43e0-93eb-1a95940c0f6c",
        timeout: int = 30
    ):
        self.base_url = base_url
        self.workspace_key = workspace_key
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self._session: Optional[aiohttp.ClientSession] = None
        self._auth_token: Optional[str] = None
        self._token_expires: Optional[datetime] = None
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self._ensure_session()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
    
    async def _ensure_session(self):
        """Ensure aiohttp session is available"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=self.timeout,
                headers={"Content-Type": "application/json"}
            )
    
    async def close(self):
        """Close the client session"""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def _ensure_auth(self) -> bool:
        """Ensure authentication token is valid"""
        if (self._auth_token and self._token_expires and 
            datetime.utcnow() < self._token_expires):
            return True
        
        try:
            await self._authenticate()
            return True
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            return False
    
    async def _authenticate(self):
        """Authenticate with ByteRover MCP server"""
        await self._ensure_session()
        
        auth_url = urljoin(self.base_url, "/v2/auth")
        auth_data = {
            "workspace_key": self.workspace_key,
            "client_type": "reagent_sydney",
            "agent_context": "multi_agent_development_stack"
        }
        
        try:
            async with self._session.post(auth_url, json=auth_data) as response:
                if response.status == 200:
                    auth_result = await response.json()
                    self._auth_token = auth_result.get("access_token")
                    expires_in = auth_result.get("expires_in", 3600)
                    self._token_expires = datetime.utcnow().replace(
                        second=0, microsecond=0
                    ) + asyncio.get_event_loop().time() + expires_in
                    
                    # Update session headers
                    self._session.headers.update({
                        "Authorization": f"Bearer {self._auth_token}"
                    })
                    logger.info("ByteRover authentication successful")
                else:
                    raise Exception(f"Auth failed with status {response.status}")
                    
        except Exception as e:
            logger.error(f"ByteRover authentication error: {e}")
            raise
    
    async def store_memory(self, memory: MemoryEntry) -> bool:
        """Store a memory entry in ByteRover"""
        if not await self._ensure_auth():
            return False
        
        await self._ensure_session()
        store_url = urljoin(self.base_url, "/v2/memory/store")
        
        # Prepare memory data for storage
        memory_data = {
            "workspace_key": self.workspace_key,
            "collection": memory.collection.value,
            "agent_role": memory.agent_role.value,
            "title": memory.title,
            "content": memory.content,
            "context": memory.context,
            "tags": memory.tags,
            "related_memories": memory.related_memories,
            "timestamp": memory.timestamp.isoformat()
        }
        
        try:
            async with self._session.post(store_url, json=memory_data) as response:
                if response.status == 200:
                    result = await response.json()
                    memory.id = result.get("memory_id")
                    logger.info(f"Memory stored successfully: {memory.title}")
                    return True
                else:
                    logger.error(f"Memory storage failed: {response.status}")
                    return False
                    
        except Exception as e:
            logger.error(f"Error storing memory: {e}")
            return False
    
    async def search_memories(self, query: MemorySearchQuery) -> MemorySearchResult:
        """Search for memories in ByteRover"""
        if not await self._ensure_auth():
            return MemorySearchResult(entries=[], total_count=0, query_time_ms=0)
        
        await self._ensure_session()
        search_url = urljoin(self.base_url, "/v2/memory/search")
        
        search_data = {
            "workspace_key": self.workspace_key,
            "query": query.query,
            "limit": query.limit,
            "include_context": query.include_context
        }
        
        if query.collections:
            search_data["collections"] = [c.value for c in query.collections]
        
        if query.agent_roles:
            search_data["agent_roles"] = [r.value for r in query.agent_roles]
        
        if query.time_range:
            search_data["time_range"] = {
                k: v.isoformat() for k, v in query.time_range.items()
            }
        
        try:
            start_time = asyncio.get_event_loop().time()
            async with self._session.post(search_url, json=search_data) as response:
                query_time = (asyncio.get_event_loop().time() - start_time) * 1000
                
                if response.status == 200:
                    result = await response.json()
                    entries = []
                    
                    for item in result.get("memories", []):
                        memory = MemoryEntry(
                            id=item.get("id"),
                            collection=MemoryCollection(item["collection"]),
                            agent_role=item["agent_role"],
                            timestamp=datetime.fromisoformat(item["timestamp"]),
                            title=item["title"],
                            content=item["content"],
                            context=item.get("context", {}),
                            tags=item.get("tags", []),
                            related_memories=item.get("related_memories", [])
                        )
                        entries.append(memory)
                    
                    return MemorySearchResult(
                        entries=entries,
                        total_count=result.get("total_count", len(entries)),
                        query_time_ms=query_time,
                        relevance_scores=result.get("relevance_scores")
                    )
                else:
                    logger.error(f"Memory search failed: {response.status}")
                    return MemorySearchResult(entries=[], total_count=0, query_time_ms=query_time)
                    
        except Exception as e:
            logger.error(f"Error searching memories: {e}")
            return MemorySearchResult(entries=[], total_count=0, query_time_ms=0)
    
    async def store_handoff(self, handoff: CrossAgentHandoff) -> bool:
        """Store a cross-agent handoff context"""
        memory = MemoryEntry(
            collection=MemoryCollection.AGENT_COORDINATION,
            agent_role=handoff.from_agent,
            title=f"Handoff to {handoff.to_agent.value}: {handoff.handoff_type}",
            content=f"""
Agent Handoff Context:
From: {handoff.from_agent.value}
To: {handoff.to_agent.value}
Type: {handoff.handoff_type}
Priority: {handoff.priority}

Context: {handoff.context}

Current State:
{json.dumps(handoff.current_state, indent=2)}

Next Steps:
{json.dumps(handoff.next_steps, indent=2)}
            """.strip(),
            context={
                "handoff_type": handoff.handoff_type,
                "from_agent": handoff.from_agent.value,
                "to_agent": handoff.to_agent.value,
                "priority": handoff.priority,
                "current_state": handoff.current_state,
                "next_steps": handoff.next_steps
            },
            tags=[
                f"handoff_{handoff.handoff_type}",
                f"from_{handoff.from_agent.value}",
                f"to_{handoff.to_agent.value}",
                f"priority_{handoff.priority}"
            ]
        )
        
        return await self.store_memory(memory)
    
    async def get_recent_context(
        self, 
        agent_context: AgentContext,
        limit: int = 5
    ) -> List[MemoryEntry]:
        """Get recent context for an agent"""
        query = MemorySearchQuery(
            query=f"recent context for {agent_context.agent_role.value}",
            collections=agent_context.focus_areas,
            limit=limit
        )
        
        result = await self.search_memories(query)
        return result.entries
    
    async def health_check(self) -> bool:
        """Check if ByteRover service is healthy"""
        try:
            await self._ensure_session()
            health_url = urljoin(self.base_url, "/health")
            
            async with self._session.get(health_url) as response:
                return response.status == 200
                
        except Exception as e:
            logger.error(f"ByteRover health check failed: {e}")
            return False