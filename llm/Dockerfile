FROM ghcr.io/ggml-org/llama.cpp:server-cuda

COPY llm/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENV CHAT_MODEL_FILENAME=Qwen3.5-9B-Q4_K_M.gguf
ENV LLM_N_GPU_LAYERS=99
ENV LLM_CONTEXT_SIZE=8192
ENV LLM_PARALLEL=2
ENV LLM_MODEL_ALIAS=qwen3.5-9b

EXPOSE 8080

ENTRYPOINT ["/entrypoint.sh"]
