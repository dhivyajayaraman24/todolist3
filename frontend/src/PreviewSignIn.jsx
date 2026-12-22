import { useState } from 'react';
import PropTypes from 'prop-types';

export default function PreviewSignIn({ error, onSignedIn }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState('');

  const handleSubmit = async (event) => {
    event.preventDefault();
    setFormError('');
    setIsSubmitting(true);

    try {
      const response = await fetch('/api/preview/login', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email, password }),
      });

      if (!response.ok) {
        throw new Error('Sign-in was not accepted.');
      }

      await onSignedIn();
    } catch (caughtError) {
      setFormError(caughtError.message);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section className="signed-out-shell" aria-labelledby="signed-out-title">
      <section className="intro">
        <p className="eyebrow">Company access required</p>
        <h1 id="signed-out-title">Simple To-Do List</h1>
        <p>Sign in to open your private task list.</p>
      </section>
      <form className="sign-in-form" onSubmit={handleSubmit}>
        <label htmlFor="email">Email</label>
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
        <label htmlFor="password">Password</label>
        <input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
        />
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'Signing in' : 'Sign in'}
        </button>
        {(error !== '' || formError !== '') && (
          <p role="alert">{formError || error}</p>
        )}
      </form>
    </section>
  );
}

PreviewSignIn.propTypes = {
  error: PropTypes.string.isRequired,
  onSignedIn: PropTypes.func.isRequired,
};
