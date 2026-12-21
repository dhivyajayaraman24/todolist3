import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import App from './App.jsx';

const originalFetch = globalThis.fetch;

afterEach(() => {
  jest.restoreAllMocks();
  if (originalFetch === undefined) {
    delete globalThis.fetch;
  } else {
    globalThis.fetch = originalFetch;
  }
});

test('renders the signed-out shell when no server session exists', async () => {
  /**
   * feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
   * task_id=TASK-001 acceptance=AC-001 verifies the React preview origin
   * serves a signed-out shell when /api/v1/session returns 401.
   */
  globalThis.fetch = jest.fn().mockResolvedValue({
    ok: false,
    status: 401,
  });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole('heading', { name: 'Simple To-Do List' }))
      .toBeInTheDocument();
  });
  expect(screen.getByText('Sign in to open your private task list.'))
    .toBeInTheDocument();
});

test('renders the signed-in shell when the server session exists', async () => {
  globalThis.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({
      displayName: 'Pilot Team Member',
      csrfToken: 'session-csrf-token',
    }),
  });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole('heading', { name: 'Pilot Team Member' }))
      .toBeInTheDocument();
  });
  expect(screen.getByRole('button', { name: 'Sign out' }))
    .toBeInTheDocument();
});

test('returns to the signed-out shell after sign-out succeeds', async () => {
  globalThis.fetch = jest
    .fn()
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        displayName: 'Pilot Team Member',
        csrfToken: 'session-csrf-token',
      }),
    })
    .mockResolvedValueOnce({
      ok: true,
      status: 204,
    });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole('button', { name: 'Sign out' }))
      .toBeInTheDocument();
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));

  await waitFor(() => {
    expect(screen.getByText('Sign in to open your private task list.'))
      .toBeInTheDocument();
  });
  expect(globalThis.fetch).toHaveBeenLastCalledWith('/auth/logout', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'X-CSRF-Token': 'session-csrf-token',
    },
  });
});

test('shows a preview sign-in error when credentials are rejected', async () => {
  globalThis.fetch = jest
    .fn()
    .mockResolvedValueOnce({
      ok: false,
      status: 401,
    })
    .mockResolvedValueOnce({
      ok: false,
      status: 401,
    });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
  });
  fireEvent.change(screen.getByLabelText('Email'), {
    target: { value: 'pilot.member@example.com' },
  });
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'incorrect-password' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

  await waitFor(() => {
    expect(screen.getByRole('alert'))
      .toHaveTextContent('Sign-in was not accepted.');
  });
});
