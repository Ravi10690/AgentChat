export interface Model {
  id: string
  label: string
}

export interface Provider {
  id: string
  label: string
  color: string
  models: Model[]
}

const PROVIDERS: Provider[] = [
  {
    id: 'openai', label: 'OpenAI', color: '#10a37f',
    models: [
      { id: 'openai/gpt-4o',      label: 'GPT-4o'      },
      { id: 'openai/gpt-4o-mini', label: 'GPT-4o mini' },
      { id: 'openai/gpt-4-turbo', label: 'GPT-4 Turbo' },
      { id: 'openai/o3-mini',     label: 'o3 mini'     },
    ],
  },
  {
    id: 'anthropic', label: 'Anthropic', color: '#d4714e',
    models: [
      { id: 'anthropic/claude-opus-4-6',   label: 'Claude Opus 4.6'   },
      { id: 'anthropic/claude-sonnet-4-6', label: 'Claude Sonnet 4.6' },
      { id: 'anthropic/claude-haiku-4-5',  label: 'Claude Haiku 4.5'  },
    ],
  },
  {
    id: 'ollama', label: 'Ollama', color: '#7c6af7',
    models: [
      { id: 'ollama/glm-5.1:cloud', label: 'GLM 5.1 Cloud' },
      { id: 'ollama/llama3.2',      label: 'Llama 3.2'     },
      { id: 'ollama/llama3.1',      label: 'Llama 3.1'     },
      { id: 'ollama/mistral',       label: 'Mistral'        },
      { id: 'ollama/codellama',     label: 'Code Llama'     },
      { id: 'ollama/qwen2.5',       label: 'Qwen 2.5'       },
    ],
  },
  {
    id: 'openrouter', label: 'OpenRouter', color: '#6366f1',
    models: [
      { id: 'openrouter/deepseek/deepseek-r1',        label: 'DeepSeek R1'       },
      { id: 'openrouter/meta-llama/llama-4-scout',    label: 'Llama 4 Scout'     },
      { id: 'openrouter/google/gemini-2.5-pro',       label: 'Gemini 2.5 Pro'    },
      { id: 'openrouter/anthropic/claude-sonnet-4-5', label: 'Claude Sonnet 4.5' },
      { id: 'openrouter/mistralai/mistral-small-3.2', label: 'Mistral Small 3.2' },
      { id: 'openrouter/qwen/qwen3-235b-a22b',        label: 'Qwen3 235B'        },
    ],
  },
]

export default PROVIDERS
