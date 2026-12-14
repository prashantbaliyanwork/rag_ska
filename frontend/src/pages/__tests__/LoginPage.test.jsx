import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { BrowserRouter } from 'react-router-dom'
import LoginPage from '../LoginPage'
import { APIKeyProvider } from '../../context/APIKeyContext'
import * as api from '../../services/api'

// Mock the API module
vi.mock('../../services/api', () => ({
  validateAPIKeyFormat: vi.fn(),
  validateAPIKey: vi.fn(),
  getErrorMessage: vi.fn(),
}))

// Mock useNavigate
const mockNavigate = vi.fn()
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom')
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  }
})

describe('LoginPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockNavigate.mockClear()
  })

  const renderLoginPage = () => {
    return render(
      <BrowserRouter>
        <APIKeyProvider>
          <LoginPage />
        </APIKeyProvider>
      </BrowserRouter>
    )
  }

  it('should render login form', () => {
    renderLoginPage()
    expect(screen.getByText('RAG Assistant')).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/Enter API key/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Sign In/i })).toBeInTheDocument()
  })

  it('should validate API key format before submission', async () => {
    api.validateAPIKeyFormat.mockReturnValue(false)

    renderLoginPage()

    const input = screen.getByPlaceholderText(/Enter API key/i)
    const button = screen.getByRole('button', { name: /Sign In/i })

    await userEvent.type(input, 'invalid_key')
    await userEvent.click(button)

    await waitFor(() => {
      expect(screen.getByText(/Invalid API key format/i)).toBeInTheDocument()
    })

    expect(api.validateAPIKey).not.toHaveBeenCalled()
    expect(mockNavigate).not.toHaveBeenCalled()
  })

  it('should validate API key with backend', async () => {
    api.validateAPIKeyFormat.mockReturnValue(true)
    api.validateAPIKey.mockResolvedValue(true)

    renderLoginPage()

    const input = screen.getByPlaceholderText(/Enter API key/i)
    const button = screen.getByRole('button', { name: /Sign In/i })

    await userEvent.type(input, 'hr_valid_key')
    await userEvent.click(button)

    await waitFor(() => {
      expect(api.validateAPIKey).toHaveBeenCalledWith('hr_valid_key')
      expect(mockNavigate).toHaveBeenCalledWith('/chat', { replace: true })
    })
  })

  it('should handle invalid API key response', async () => {
    api.validateAPIKeyFormat.mockReturnValue(true)
    api.validateAPIKey.mockResolvedValue(false)

    renderLoginPage()

    const input = screen.getByPlaceholderText(/Enter API key/i)
    const button = screen.getByRole('button', { name: /Sign In/i })

    await userEvent.type(input, 'hr_invalid_key')
    await userEvent.click(button)

    await waitFor(() => {
      expect(screen.getByText(/Invalid API key/i)).toBeInTheDocument()
    })

    expect(mockNavigate).not.toHaveBeenCalled()
  })

  it('should handle network error', async () => {
    api.validateAPIKeyFormat.mockReturnValue(true)
    api.validateAPIKey.mockRejectedValue(new Error('Network error'))
    api.getErrorMessage.mockReturnValue('Connection error. Check that the backend is running.')

    renderLoginPage()

    const input = screen.getByPlaceholderText(/Enter API key/i)
    const button = screen.getByRole('button', { name: /Sign In/i })

    await userEvent.type(input, 'hr_valid_key')
    await userEvent.click(button)

    await waitFor(() => {
      expect(screen.getByText(/Connection error/i)).toBeInTheDocument()
    })

    expect(mockNavigate).not.toHaveBeenCalled()
  })

  it('should disable submit button during validation', async () => {
    api.validateAPIKeyFormat.mockReturnValue(true)
    api.validateAPIKey.mockImplementation(
      () => new Promise((resolve) => setTimeout(() => resolve(true), 100))
    )

    renderLoginPage()

    const input = screen.getByPlaceholderText(/Enter API key/i)
    const button = screen.getByRole('button', { name: /Sign In/i })

    await userEvent.type(input, 'hr_valid_key')
    await userEvent.click(button)

    expect(button).toBeDisabled()

    await waitFor(() => {
      expect(button).not.toBeDisabled()
    })
  })

  it('should accept API keys starting with hr_', async () => {
    api.validateAPIKeyFormat.mockReturnValue(true)
    api.validateAPIKey.mockResolvedValue(true)

    renderLoginPage()

    const input = screen.getByPlaceholderText(/Enter API key/i)
    const button = screen.getByRole('button', { name: /Sign In/i })

    await userEvent.type(input, 'hr_key_12345')
    await userEvent.click(button)

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith('/chat', { replace: true })
    })
  })

  it('should accept API keys starting with finance_', async () => {
    api.validateAPIKeyFormat.mockReturnValue(true)
    api.validateAPIKey.mockResolvedValue(true)

    renderLoginPage()

    const input = screen.getByPlaceholderText(/Enter API key/i)
    const button = screen.getByRole('button', { name: /Sign In/i })

    await userEvent.type(input, 'finance_key_67890')
    await userEvent.click(button)

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith('/chat', { replace: true })
    })
  })
})
