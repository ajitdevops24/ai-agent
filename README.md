# AI Agent Development

Build AI agents from scratch in Python, from a first chatbot to a production-ready Research AI Agent Platform, running on local models with Ollama.

## What You Will Build
- AI agents from scratch, and the core architecture behind modern AI agents
- AI assistants with conversation memory, tool usage, document processing and Retrieval-Augmented Generation (RAG)
- Autonomous agents with planning, reasoning, memory and advanced RAG
- Agents integrated with external tools and data sources using the Model Context Protocol (MCP)
- Multi-agent systems where specialized agents work together on complex problems
- Production-ready agents using LangGraph, CrewAI and LangChain
- A complete AI Research Agent that researches, verifies findings, keeps notes and writes structured reports
- A deployed capstone project: Research AI Agent Platform

## Tech Stack
Python, Ollama (`qwen3:1.7b`,`qwen3:4b`), OpenAI-compatible API, python-dotenv, Git, VS Code on WSL (Ubuntu). More added as the days progress (LangChain, LangGraph, CrewAI, MCP, FastAPI, Docker).

## Prerequisites
1. Python 3.10+ (`python3 --version`)
2. Visual Studio Code with the WSL extension
3. WSL (Ubuntu) with `zstd` installed
4. Ollama, with the model pulled: `ollama pull qwen3:1.7b`
5. A virtual environment with the packages in `requirements.txt`

## Quick Start
```bash
git clone https://github.com/ajitdevops24/ai-agent.git
cd ai-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
ollama run qwen3:1.7b
```

## Roadmap (21 days)

**Days 1-6: Build the Foundation**
- Chatbot, conversation memory, prompt engineering, tools, document apps, first RAG system

**Days 7-13: Enter the World of AI Agents**
- First agent, MCP, autonomous agents, advanced planning, memory engineering, advanced RAG, MCP in depth

**Days 14-15: Advanced and Production-Ready Agents**
- Multi-agent systems, orchestration, making agents production-ready

**Days 16-17: Agent Engineering Frameworks**
- LangGraph and CrewAI

**Day 18: Autonomous Research Agent**
- Search, read, verify evidence and write a grounded report

**Day 19: LangChain DevOps Agent**
- LangChain RAG chain and MCP-backed agent with live system tools

**Days 20-21: Research Agent and Capstone**
- AI Research Agent, deployment, capstone: Research AI Agent Platform

## Progress
| Day | Topic | Status |
|-----|-------|--------|
| [Day 01](./Day01-hello-ai) | Hello AI: first call to a local LLM | ✅ |
| [Day 02](./Day02-chat-memory) | Chat assistant with conversation memory | ✅ |
| [Day 03](./Day03-prompt-engineering) | Prompt engineering: role-based assistants | ✅ |
| [Day 04](./Day04-ai-tools) | Tools: time, dice, password generator | ✅ |
| [Day 05](./Day05-ai-document) | Document assistant: summarize, explain, ask | ✅ |
| [Day 06](./Day06-first-rag) | First RAG: DevOps knowledge assistant with embeddings | ✅ |
| [Day 07](./Day07-first-agent) | First AI agent: the model plans which tool to use, Python runs it | ✅ |
| [Day 08](./Day08-mcp-basics) | MCP basics: the agent discovers and calls tools from an MCP server | ✅ |
| [Day 09](./Day09-autonomous-agents) | Autonomous agent: plans, calls MCP tools, remembers results, and finishes with an answer | ✅ |
| [Day 10](./Day10-agent-planning) | Agent planning: plan first, then execute tasks | ✅ |
| [Day 11](./Day11-memory-engineering) | Memory: save facts and recall them with embeddings | ✅ |
| [Day 12](./Day12-advanced-rag) | Advanced RAG: chunking, hybrid search and a retrieval test | ✅ |
| [Day 13](./Day13-mcp-in-depth) | MCP in depth: one agent, several MCP servers (stdio and HTTP), resources and a multi-step loop | ✅ |
| [Day 14](./Day14-multi-agent) | Multi-agent system: research, coding and review agents with a manager and a revision loop | ✅ |
| [Day 15](./Day15-production-agents) | Production-ready agents: config, retries, validation, logging and enforced permissions | ✅ |
| [Day 16](./Day16-langgraph-approval) | LangGraph agent with human approval: a graph that pauses before every tool call | ✅ |
| [Day 17](./Day17-crewai) | CrewAI sequential multi-agent workflow: checker, coder and reviewer with MCP tools | ✅ |
| [Day 18](./Day18-research-agent) | Autonomous research agent: search, read, verify evidence and write a grounded report | ✅ |
| [Day 19](./Day19-langchain) | LangChain RAG chain and MCP-backed DevOps agent with live system tools | ✅ |
| [Day 20](./Day20-Ai-Agent-Deployment) | Deployment: the agent as a FastAPI service in Docker with health checks, rate limit, retry and timeout | ✅ |
| [Day 21](./Day21-devops-assistant) | Capstone: a web page on the agent API with live tool trace, MCP tools, runbook RAG and an evaluation | ✅ |

## Author
Ajit Kumar Satapathy
