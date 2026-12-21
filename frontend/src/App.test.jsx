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
      status: 200,
      json: async () => [],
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

test('adds a task with a UUID fallback when randomUUID is unavailable', async () => {
  /**
   * feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
   * task_id=TASK-002 acceptance=AC-006 verifies signed-in users can create
   * records with UUID-form ids without relying on browser-only randomUUID.
   */
  const originalCrypto = globalThis.crypto;
  Object.defineProperty(globalThis, 'crypto', {
    configurable: true,
    value: {},
  });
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
      status: 200,
      json: async () => [],
    })
    .mockImplementationOnce(async (_url, options) => ({
      ok: true,
      status: 201,
      json: async () => ({
        id: JSON.parse(options.body).id,
        title: 'Prepare the rollout checklist',
        completed: false,
      }),
    }));

  render(<App />);

  await waitFor(() => {
    expect(screen.getByLabelText('Task title')).toBeInTheDocument();
  });
  fireEvent.change(screen.getByLabelText('Task title'), {
    target: { value: 'Prepare the rollout checklist' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Add task' }));

  await waitFor(() => {
    expect(screen.getByText('Prepare the rollout checklist'))
      .toBeInTheDocument();
  });
  const createCall = globalThis.fetch.mock.calls.find(([url, options]) => (
    url === '/api/v1/tasks' && options?.method === 'POST'
  ));
  const body = JSON.parse(createCall[1].body);
  expect(body.id)
    .toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  expect(createCall[1].headers['X-CSRF-Token']).toBe('session-csrf-token');

  Object.defineProperty(globalThis, 'crypto', {
    configurable: true,
    value: originalCrypto,
  });
});

test('updates a loaded task status with the session CSRF token', async () => {
  /**
   * feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
   * task_id=TASK-002 acceptance=AC-006 verifies signed-in users can change
   * seeded task statuses through the same owner-bound task workflow.
   */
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
      status: 200,
      json: async () => [
        {
          id: '22222222-2222-4222-8222-222222222222',
          title: 'Review the agenda for the team sync',
          completed: false,
        },
      ],
    })
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        id: '22222222-2222-4222-8222-222222222222',
        title: 'Review the agenda for the team sync',
        completed: true,
      }),
    });

  render(<App />);

  const taskCheckbox = await screen.findByRole('checkbox', {
    name: 'Review the agenda for the team sync',
  });
  fireEvent.click(taskCheckbox);

  await waitFor(() => {
    expect(taskCheckbox).toBeChecked();
  });
  expect(globalThis.fetch).toHaveBeenLastCalledWith(
    '/api/v1/tasks/22222222-2222-4222-8222-222222222222',
    {
      method: 'PATCH',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': 'session-csrf-token',
      },
      body: JSON.stringify({ completed: true }),
    },
  );
});

test('shows retryable task and sign-out errors inside the signed-in shell', async () => {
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
      ok: false,
      status: 503,
    })
    .mockResolvedValueOnce({
      ok: false,
      status: 500,
    });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole('alert'))
      .toHaveTextContent('Tasks could not be loaded.');
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));

  await waitFor(() => {
    expect(screen.getByRole('alert')).toHaveTextContent('Sign-out failed.');
  });
});

test('validates a new task title before submitting it', async () => {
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
      status: 200,
      json: async () => [],
    });

  render(<App />);

  await screen.findByLabelText('Task title');
  fireEvent.change(screen.getByLabelText('Task title'), {
    target: { value: '   ' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Add task' }));

  expect(await screen.findByRole('alert'))
    .toHaveTextContent('Enter a task title.');
  expect(globalThis.fetch).toHaveBeenCalledTimes(2);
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
