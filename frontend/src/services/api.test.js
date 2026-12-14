import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import axios from 'axios'
import { chatService, sessionService } from './api'

// Mock axios
vi.mock('axios')

describe('API Service Layer', () => {
  let mockAxios

  beforeEach(() => {
    // Clear sessionStorage before each test
    sessionStorage.clear()
    vi.clearAllMocks()

    // Mock axios.create to return a mock instance
    mockAxios = {
      post: vi.fn(),
      get: vi.fn(),
      delete: vi.fn(),
      interceptors: {
        request: { use: vi.fn() },
        response: { use: vi.fn() },
      },
    }

    axios.create.mockReturnValue(mockAxios)
  })

  afterEach(() => {
    vi.clearAllMocks()
    sessionStorage.clear()
  })

  describe('chatService.sendMessage', () => {
    it('should send a message with session ID', async () => {
      const mockResponse = {
        data: {
          session_id: 'session-123',
          answer: 'This is an answer',
          citations: ['doc1.pdf', 'doc2.pdf'],
          confidence: 0.95,
          turn_number: 1,
        },
      }

      mockAxios.post.mockResolvedValue(mockResponse)

      // Re-import to get fresh instance with mocked axios
      const { chatService: service } = await import('./api')

      const result = await service.sendMessage(
        'test-api-key',
        'session-123',
        'What is the company policy?'
      )

      expect(result).toEqual(mockResponse.data)
      expect(mockAxios.post).toHaveBeenCalledWith('/chat', {
        question: 'What is the company policy?',
        session_id: 'session-123',
      })
    })

    it('should send a message without session ID (new session)', async () => {
      const mockResponse = {
        data: {
          session_id: 'session-456',
          answer: 'This is an answer',
          citations: [],
          confidence: 0.85,
          turn_number: 1,
        },
      }

      mockAxios.post.mockResolvedValue(mockResponse)

      const { chatService: service } = await import('./api')

      const result = await service.sendMessage(
        'test-api-key',
        null,
        'First question'
      )

      expect(result).toEqual(mockResponse.data)
      expect(mockAxios.post).toHaveBeenCalledWith('/chat', {
        question: 'First question',
        session_id: null,
      })
    })

    it('should handle 401 Unauthorized error', async () => {
      const mockError = {
        response: {
          status: 401,
          data: { message: 'Invalid API key' },
        },
        config: { url: '/chat', method: 'post', _startTime: Date.now() },
        request: {},
      }

      mockAxios.post.mockRejectedValue(mockError)

      const { chatService: service } = await import('./api')

      try {
        await service.sendMessage('invalid-key', null, 'question')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(401)
        expect(error.message).toBe('Invalid API key')
        expect(error.type).toBe('auth')
      }
    })

    it('should handle 403 Forbidden error', async () => {
      const mockError = {
        response: {
          status: 403,
          data: { message: 'Access denied' },
        },
        config: { url: '/chat', method: 'post', _startTime: Date.now() },
        request: {},
      }

      mockAxios.post.mockRejectedValue(mockError)

      const { chatService: service } = await import('./api')

      try {
        await service.sendMessage('test-key', null, 'question')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(403)
        expect(error.message).toBe('Access denied')
        expect(error.type).toBe('auth')
      }
    })

    it('should handle 500 Server error', async () => {
      const mockError = {
        response: {
          status: 500,
          data: { message: 'Internal server error' },
        },
        config: { url: '/chat', method: 'post', _startTime: Date.now() },
        request: {},
      }

      mockAxios.post.mockRejectedValue(mockError)

      const { chatService: service } = await import('./api')

      try {
        await service.sendMessage('test-key', null, 'question')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(500)
        expect(error.type).toBe('server')
      }
    })

    it('should handle network error', async () => {
      const mockError = {
        request: {},
        config: { url: '/chat', method: 'post', _startTime: Date.now() },
      }

      mockAxios.post.mockRejectedValue(mockError)

      const { chatService: service } = await import('./api')

      try {
        await service.sendMessage('test-key', null, 'question')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(0)
        expect(error.type).toBe('network')
        expect(error.message).toContain('Network error')
      }
    })
  })

  describe('sessionService.listSessions', () => {
    it('should retrieve list of sessions', async () => {
      const mockResponse = {
        data: {
          sessions: [
            { session_id: 'sess-1', created_at: '2024-01-01', turn_count: 5 },
            { session_id: 'sess-2', created_at: '2024-01-02', turn_count: 3 },
          ],
        },
      }

      mockAxios.get.mockResolvedValue(mockResponse)

      const { sessionService: service } = await import('./api')

      const result = await service.listSessions('test-api-key')

      expect(result).toEqual(mockResponse.data.sessions)
      expect(mockAxios.get).toHaveBeenCalledWith('/sessions')
    })

    it('should return empty array when no sessions exist', async () => {
      const mockResponse = {
        data: {
          sessions: [],
        },
      }

      mockAxios.get.mockResolvedValue(mockResponse)

      const { sessionService: service } = await import('./api')

      const result = await service.listSessions('test-api-key')

      expect(result).toEqual([])
    })

    it('should handle 401 error on listSessions', async () => {
      const mockError = {
        response: {
          status: 401,
          data: { message: 'Invalid API key' },
        },
        config: { url: '/sessions', method: 'get', _startTime: Date.now() },
        request: {},
      }

      mockAxios.get.mockRejectedValue(mockError)

      const { sessionService: service } = await import('./api')

      try {
        await service.listSessions('invalid-key')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(401)
        expect(error.type).toBe('auth')
      }
    })
  })

  describe('sessionService.getSession', () => {
    it('should retrieve a specific session', async () => {
      const mockResponse = {
        data: {
          session_id: 'session-123',
          created_at: '2024-01-01',
          turns: [
            {
              turn_number: 1,
              question: 'What is the policy?',
              answer: 'The policy is...',
              citations: [],
            },
          ],
        },
      }

      mockAxios.get.mockResolvedValue(mockResponse)

      const { sessionService: service } = await import('./api')

      const result = await service.getSession('test-api-key', 'session-123')

      expect(result).toEqual(mockResponse.data)
      expect(mockAxios.get).toHaveBeenCalledWith('/session/session-123')
    })

    it('should handle missing session error', async () => {
      const mockError = {
        response: {
          status: 404,
          data: { message: 'Session not found' },
        },
        config: { url: '/session/nonexistent', method: 'get', _startTime: Date.now() },
        request: {},
      }

      mockAxios.get.mockRejectedValue(mockError)

      const { sessionService: service } = await import('./api')

      try {
        await service.getSession('test-api-key', 'nonexistent')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(404)
        expect(error.type).toBe('server')
      }
    })
  })

  describe('sessionService.deleteSession', () => {
    it('should delete a session', async () => {
      const mockResponse = {
        data: {
          status: 'deleted',
        },
      }

      mockAxios.delete.mockResolvedValue(mockResponse)

      const { sessionService: service } = await import('./api')

      const result = await service.deleteSession('test-api-key', 'session-123')

      expect(result).toEqual(mockResponse.data)
      expect(mockAxios.delete).toHaveBeenCalledWith('/session/session-123')
    })

    it('should handle delete error', async () => {
      const mockError = {
        response: {
          status: 403,
          data: { message: 'Cannot delete session' },
        },
        config: { url: '/session/session-123', method: 'delete', _startTime: Date.now() },
        request: {},
      }

      mockAxios.delete.mockRejectedValue(mockError)

      const { sessionService: service } = await import('./api')

      try {
        await service.deleteSession('test-api-key', 'session-123')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(403)
        expect(error.type).toBe('auth')
      }
    })
  })

  describe('Error handling', () => {
    it('should handle request setup error', async () => {
      const mockError = new Error('Request config error')
      mockAxios.post.mockRejectedValue(mockError)

      const { chatService: service } = await import('./api')

      try {
        await service.sendMessage('test-key', null, 'question')
        expect.fail('Should have thrown')
      } catch (error) {
        expect(error.status).toBe(0)
        expect(error.type).toBe('network')
      }
    })
  })

  describe('API key management', () => {
    it('should clear API key after request', async () => {
      const mockResponse = {
        data: { session_id: 'sess-1', created_at: '2024-01-01', turn_count: 0 },
      }

      mockAxios.get.mockResolvedValue(mockResponse)

      const { sessionService: service } = await import('./api')

      await service.listSessions('test-api-key')

      // API key should be cleared from sessionStorage
      expect(sessionStorage.getItem('apiKey')).toBeNull()
    })

    it('should clear API key even on error', async () => {
      const mockError = {
        response: {
          status: 401,
          data: { message: 'Invalid API key' },
        },
        config: { url: '/sessions', method: 'get', _startTime: Date.now() },
        request: {},
      }

      mockAxios.get.mockRejectedValue(mockError)

      const { sessionService: service } = await import('./api')

      try {
        await service.listSessions('invalid-key')
      } catch (error) {
        // Expected error
      }

      // API key should still be cleared
      expect(sessionStorage.getItem('apiKey')).toBeNull()
    })
  })
})
