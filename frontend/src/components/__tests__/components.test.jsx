import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import LoginComponent from '../LoginComponent';
import ChatComponent from '../ChatComponent';
import CitationDisplay from '../CitationDisplay';
import SessionSelector from '../SessionSelector';
import ErrorHandler from '../ErrorHandler';

describe('UI Components', () => {
  describe('LoginComponent', () => {
    it('renders login form with API key input', () => {
      const mockSubmit = vi.fn();
      render(<LoginComponent onSubmit={mockSubmit} />);
      
      const input = screen.getByPlaceholderText(/Enter API key/i);
      expect(input).toBeInTheDocument();
      expect(input.type).toBe('password');
    });

    it('displays error message when provided', () => {
      const mockSubmit = vi.fn();
      const errorMsg = 'Invalid API key';
      render(<LoginComponent onSubmit={mockSubmit} error={errorMsg} />);
      
      expect(screen.getByText(errorMsg)).toBeInTheDocument();
    });

    it('renders sign in button', () => {
      const mockSubmit = vi.fn();
      render(<LoginComponent onSubmit={mockSubmit} />);
      
      expect(screen.getByRole('button', { name: /Sign In/i })).toBeInTheDocument();
    });
  });

  describe('ChatComponent', () => {
    it('renders with no messages initially', () => {
      const mockSend = vi.fn();
      render(<ChatComponent onSendMessage={mockSend} messages={[]} />);
      
      expect(screen.getByText(/No messages yet/i)).toBeInTheDocument();
    });

    it('displays messages from messages array', () => {
      const mockSend = vi.fn();
      const messages = [
        { sender: 'User', text: 'Hello', timestamp: new Date() },
        { sender: 'Assistant', text: 'Hi there!', timestamp: new Date() }
      ];
      render(<ChatComponent onSendMessage={mockSend} messages={messages} />);
      
      expect(screen.getByText('Hello')).toBeInTheDocument();
      expect(screen.getByText('Hi there!')).toBeInTheDocument();
    });

    it('shows loading state', () => {
      const mockSend = vi.fn();
      render(<ChatComponent onSendMessage={mockSend} isLoading={true} messages={[]} />);
      
      expect(screen.getByText(/Assistant is thinking/i)).toBeInTheDocument();
    });

    it('displays error banner when error provided', () => {
      const mockSend = vi.fn();
      const errorMsg = 'Connection failed';
      render(<ChatComponent onSendMessage={mockSend} messages={[]} error={errorMsg} />);
      
      expect(screen.getByText(errorMsg)).toBeInTheDocument();
    });

    it('renders input field and send button', () => {
      const mockSend = vi.fn();
      render(<ChatComponent onSendMessage={mockSend} messages={[]} />);
      
      expect(screen.getByPlaceholderText(/Type your question here/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Send/i })).toBeInTheDocument();
    });
  });

  describe('CitationDisplay', () => {
    it('shows no citations message when empty', () => {
      render(<CitationDisplay citations={[]} />);
      expect(screen.getByText(/No citations available/i)).toBeInTheDocument();
    });

    it('displays citations list', () => {
      const citations = [
        { document: 'HR Policy', section: 'Benefits', version: '1' },
        { document: 'Finance Guide', section: 'Expenses', version: '2' }
      ];
      render(<CitationDisplay citations={citations} />);
      
      expect(screen.getByText('HR Policy')).toBeInTheDocument();
      expect(screen.getByText('Finance Guide')).toBeInTheDocument();
      expect(screen.getByText('Source Documents (2)')).toBeInTheDocument();
    });

    it('renders sections and versions', () => {
      const citations = [
        { document: 'Test Doc', section: 'Section A', version: '1', preview: 'Preview text' }
      ];
      render(<CitationDisplay citations={citations} />);
      
      expect(screen.getByText('Section A')).toBeInTheDocument();
      expect(screen.getByText('v1')).toBeInTheDocument();
    });
  });

  describe('SessionSelector', () => {
    it('renders dropdown button', () => {
      const mockSelect = vi.fn();
      const mockCreate = vi.fn();
      render(<SessionSelector onSelectSession={mockSelect} onCreateNew={mockCreate} sessions={[]} />);
      
      expect(screen.getByRole('button', { name: /Sessions/i })).toBeInTheDocument();
    });

    it('shows create new button in dropdown', () => {
      const mockSelect = vi.fn();
      const mockCreate = vi.fn();
      const { getByRole } = render(
        <SessionSelector onSelectSession={mockSelect} onCreateNew={mockCreate} sessions={[]} />
      );
      
      getByRole('button', { name: /Sessions/i }).click();
      expect(screen.getByText(/New Session/i)).toBeInTheDocument();
    });

    it('displays sessions list', () => {
      const mockSelect = vi.fn();
      const mockCreate = vi.fn();
      const sessions = [
        { session_id: 'session-123', created_at: new Date(), turn_count: 5 },
        { session_id: 'session-456', created_at: new Date(), turn_count: 3 }
      ];
      
      const { getByRole } = render(
        <SessionSelector onSelectSession={mockSelect} onCreateNew={mockCreate} sessions={sessions} />
      );
      
      getByRole('button', { name: /Sessions/i }).click();
      expect(screen.getByText(/5 turns/i)).toBeInTheDocument();
      expect(screen.getByText(/3 turns/i)).toBeInTheDocument();
    });
  });

  describe('ErrorHandler', () => {
    it('returns null when no error', () => {
      const { container } = render(<ErrorHandler error={null} />);
      expect(container.firstChild).toBeNull();
    });

    it('displays auth error with lock icon', () => {
      render(<ErrorHandler error="Invalid credentials" type="auth" />);
      
      expect(screen.getByText('Authentication Error')).toBeInTheDocument();
      expect(screen.getByText(/Invalid credentials/i)).toBeInTheDocument();
    });

    it('displays network error', () => {
      render(<ErrorHandler error="Connection timeout" type="network" />);
      
      expect(screen.getByText('Connection Error')).toBeInTheDocument();
      expect(screen.getByText(/Connection timeout/i)).toBeInTheDocument();
    });

    it('displays server error', () => {
      render(<ErrorHandler error="Internal server error" type="server" />);
      
      expect(screen.getByText('Server Error')).toBeInTheDocument();
      expect(screen.getByText(/Internal server error/i)).toBeInTheDocument();
    });

    it('handles error objects with message property', () => {
      const errorObj = { message: 'Error message from object' };
      render(<ErrorHandler error={errorObj} type="server" />);
      
      expect(screen.getByText('Error message from object')).toBeInTheDocument();
    });
  });
});
