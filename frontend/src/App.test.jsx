import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import App, { localPreviewAccessEnabled } from './App.jsx';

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
   * feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
   * task_id=TASK-001 acceptance=AC-001 verifies the React preview origin
   * serves a retryable SSO welcome when /api/v1/session returns 401.
   */
  globalThis.fetch = jest.fn().mockResolvedValue({
    ok: false,
    status: 401,
  });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole('heading', { name: 'One place for your tasks.' }))
      .toBeInTheDocument();
  });
  expect(screen.getByRole('button', { name: 'Sign in with company SSO' }))
    .toHaveAttribute('href', '/auth/login');
  expect(screen.getByText('Locked to the approved pilot group.'))
    .toBeInTheDocument();
});

test('limits preview sign-in to local preview hosts', () => {
  /**
   * feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
   * task_id=TASK-001 acceptance=AC-001 verifies hosted sign-in keeps the
   * welcome view on the company SSO path instead of preview credentials.
   */
  expect(localPreviewAccessEnabled('localhost')).toBe(true);
  expect(localPreviewAccessEnabled('app.localhost')).toBe(true);
  expect(localPreviewAccessEnabled('pilot.example.test')).toBe(false);
});

test('renders the signed-in shell when the server session exists', async () => {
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

  await waitFor(() => {
    expect(screen.getByRole('heading', { name: 'My tasks' }))
      .toBeInTheDocument();
  });
  expect(screen.getByRole('button', { name: 'Sign out' }))
    .toBeInTheDocument();
});

test('submits sign-out through a same-origin form post', async () => {
  /**
   * feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
   * task_id=TASK-001 acceptance=AC-002 verifies sign out posts to
   * relative /auth/logout and clears protected task UI state.
   */
  const requestSubmit = jest
    .spyOn(HTMLFormElement.prototype, 'requestSubmit')
    .mockImplementation(() => {});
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
          id: '11111111-1111-4111-8111-111111111111',
          title: 'Reconcile pilot feedback',
          completed: false,
        },
      ],
    });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole('button', { name: 'Sign out' }))
      .toBeInTheDocument();
  });
  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));

  expect(requestSubmit).toHaveBeenCalledTimes(1);
  expect(globalThis.fetch).toHaveBeenCalledTimes(2);
  expect(globalThis.fetch).not.toHaveBeenCalledWith(
    '/auth/logout',
    expect.anything(),
  );
  expect(document.querySelector('form[action="/auth/logout"]'))
    .toHaveAttribute('method', 'post');
  expect(screen.getByDisplayValue('session-csrf-token'))
    .toHaveAttribute('name', 'csrfToken');
  expect(screen.queryByText('Reconcile pilot feedback')).not.toBeInTheDocument();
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
    expect(screen.getByLabelText('Task title (required)')).toBeInTheDocument();
  });
  fireEvent.change(screen.getByLabelText('Task title (required)'), {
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
   * feature_id=REQ-004 run_id=9572a8135e1e4908bf58f0c492d96355
   * task_id=TASK-004 acceptance=AC-007 verifies the desired boolean is sent
   * to PATCH and the row/counts update only from the returned saved state.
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

  const taskToggle = await screen.findByRole('button', {
    name: 'Toggle completion for Review the agenda for the team sync',
  });
  fireEvent.click(taskToggle);

  expect(taskToggle).toHaveAttribute('aria-pressed', 'false');
  expect(screen.getByText('1 incomplete · 0 complete')).toBeInTheDocument();

  await waitFor(() => {
    expect(taskToggle).toHaveAttribute('aria-pressed', 'true');
  });
  expect(screen.getByText('0 incomplete · 1 complete')).toBeInTheDocument();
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

test('keeps confirmed completion visible and retries the same value', async () => {
  /**
   * feature_id=REQ-005 run_id=9572a8135e1e4908bf58f0c492d96355
   * task_id=TASK-004 acceptance=AC-008 verifies a failed completion save
   * leaves the last saved status visible and retries the requested boolean.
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
          id: '44444444-4444-4444-8444-444444444444',
          title: 'Send the pilot update',
          completed: false,
        },
      ],
    })
    .mockResolvedValueOnce({
      ok: false,
      status: 503,
    })
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => ({
        id: '44444444-4444-4444-8444-444444444444',
        title: 'Send the pilot update',
        completed: true,
      }),
    });

  render(<App />);

  const taskToggle = await screen.findByRole('button', {
    name: 'Toggle completion for Send the pilot update',
  });
  fireEvent.click(taskToggle);

  await waitFor(() => {
    expect(screen.getByRole('alert'))
      .toHaveTextContent(
        'Couldn’t save the change. The last saved status is shown. Try again.',
      );
  });
  expect(taskToggle).toHaveAttribute('aria-pressed', 'false');

  fireEvent.click(screen.getByRole('button', { name: 'Retry' }));

  await waitFor(() => {
    expect(taskToggle).toHaveAttribute('aria-pressed', 'true');
  });
  expect(globalThis.fetch).toHaveBeenNthCalledWith(
    3,
    '/api/v1/tasks/44444444-4444-4444-8444-444444444444',
    expect.objectContaining({
      body: JSON.stringify({ completed: true }),
      method: 'PATCH',
    }),
  );
  expect(globalThis.fetch).toHaveBeenNthCalledWith(
    4,
    '/api/v1/tasks/44444444-4444-4444-8444-444444444444',
    expect.objectContaining({
      body: JSON.stringify({ completed: true }),
      method: 'PATCH',
    }),
  );
});

test('reconciles a lost completion response before offering retry', async () => {
  /**
   * feature_id=REQ-005 run_id=9572a8135e1e4908bf58f0c492d96355
   * task_id=TASK-004 acceptance=AC-008 verifies a lost PATCH response is
   * reconciled by read-back and does not replay as an accidental toggle.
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
          id: '55555555-5555-4555-8555-555555555555',
          title: 'Archive finished pilot notes',
          completed: false,
        },
      ],
    })
    .mockRejectedValueOnce(new TypeError('connection closed'))
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => [
        {
          id: '55555555-5555-4555-8555-555555555555',
          title: 'Archive finished pilot notes',
          completed: true,
        },
      ],
    });

  render(<App />);

  const taskToggle = await screen.findByRole('button', {
    name: 'Toggle completion for Archive finished pilot notes',
  });
  fireEvent.click(taskToggle);

  await waitFor(() => {
    expect(taskToggle).toHaveAttribute('aria-pressed', 'true');
  });
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(globalThis.fetch).toHaveBeenNthCalledWith(4, '/api/v1/tasks', {
    cache: 'no-store',
    credentials: 'same-origin',
  });
});

test('shows retryable task errors inside the signed-in shell', async () => {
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
    });

  render(<App />);

  await waitFor(() => {
    expect(screen.getByRole('alert'))
      .toHaveTextContent('Tasks could not be loaded.');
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

  await screen.findByLabelText('Task title (required)');
  fireEvent.change(screen.getByLabelText('Task title (required)'), {
    target: { value: '   ' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Add task' }));

  expect(await screen.findByRole('alert'))
    .toHaveTextContent('Enter a task title.');
  expect(globalThis.fetch).toHaveBeenCalledTimes(2);
});

test('reconciles a lost create response without duplicating the task', async () => {
  /**
   * feature_id=REQ-005 run_id=9572a8135e1e4908bf58f0c492d96355
   * task_id=TASK-002 acceptance=AC-004 verifies an uncertain create
   * response is confirmed by re-reading server tasks without retry copies.
   */
  const savedTask = {
    id: '33333333-3333-4333-8333-333333333333',
    title: 'Confirm deployment notes',
    completed: false,
  };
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
    .mockRejectedValueOnce(new TypeError('connection closed'))
    .mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => [savedTask],
    });
  const randomUUID = jest
    .spyOn(globalThis.crypto, 'randomUUID')
    .mockReturnValue(savedTask.id);

  render(<App />);

  const titleInput = await screen.findByLabelText('Task title (required)');
  fireEvent.change(titleInput, {
    target: { value: 'Confirm deployment notes' },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Add task' }));

  await waitFor(() => {
    expect(screen.getByText('Confirm deployment notes')).toBeInTheDocument();
  });
  expect(screen.getAllByText('Confirm deployment notes')).toHaveLength(1);
  expect(titleInput).toHaveValue('');
  expect(screen.getByRole('status')).toHaveTextContent('Task added.');
  expect(globalThis.fetch).toHaveBeenNthCalledWith(4, '/api/v1/tasks', {
    cache: 'no-store',
    credentials: 'same-origin',
  });

  randomUUID.mockRestore();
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
