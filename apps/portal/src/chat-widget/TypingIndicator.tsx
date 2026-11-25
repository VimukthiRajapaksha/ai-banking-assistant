import { useSyncExternalStore } from 'react';
import { Box, CircularProgress, Paper, Typography } from '@wso2/oxygen-ui';
import { subscribeToTurnStep, turnStep } from '../api/chatClient';
import { ChatAvatar } from './ChatAvatar';

/** The assistant is composing a reply.
 *
 * This app's turns are slow -- a question can involve a token exchange, a
 * consent check and two bank calls -- and without it the panel looks like it
 * dropped the message.
 *
 * Until the agent reports a step, typing dots in the bubble the reply will
 * occupy. Once it does, the step as a status line instead: no bubble, small
 * muted text with a shimmer, and a spinner in front. In a bubble with body
 * text the step read like a reply from the assistant; everything here is
 * chosen so it reads as "still working" instead.
 */
export function TypingIndicator() {
  // What the assistant is doing right now, when the agent reports it: each
  // tool it calls, by the tool's own title. Its steps, not its reasoning.
  const step = useSyncExternalStore(subscribeToTurnStep, turnStep);
  return (
    <Box sx={{ display: 'flex', alignItems: step ? 'center' : 'flex-start', gap: 1 }}>
      <ChatAvatar role="assistant" />
      {step ? <StepStatus step={step} /> : <TypingDots />}
    </Box>
  );
}

function StepStatus({ step }: { step: string }) {
  return (
    <Box
      role="status"
      aria-live="polite"
      aria-label={`The assistant is working: ${step}`}
      sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 0.5 }}
    >
      <CircularProgress
        size={12}
        thickness={5}
        aria-hidden
        sx={{
          color: 'text.disabled',
          // Without motion a spinner is a static ring, which still marks the
          // line as a status rather than a message.
          '@media (prefers-reduced-motion: reduce)': { animation: 'none' },
        }}
      />
      {/* Keyed by the step, so each new step fades in rather than jumping. */}
      <Typography
        key={step}
        variant="caption"
        aria-hidden
        sx={(theme) => ({
          color: 'text.secondary',
          // A highlight sweeping across muted text: the convention for "the
          // assistant is working" in chat products.
          backgroundImage: `linear-gradient(90deg, ${theme.palette.text.disabled} 0%, ${theme.palette.text.primary} 50%, ${theme.palette.text.disabled} 100%)`,
          backgroundSize: '200% 100%',
          backgroundClip: 'text',
          WebkitBackgroundClip: 'text',
          WebkitTextFillColor: 'transparent',
          animation: 'chat-step-in 200ms ease-out, chat-step-shimmer 1.8s linear infinite',
          '@media (prefers-reduced-motion: reduce)': {
            animation: 'none',
            backgroundImage: 'none',
            WebkitTextFillColor: 'currentColor',
          },
          '@keyframes chat-step-in': { from: { opacity: 0 }, to: { opacity: 1 } },
          '@keyframes chat-step-shimmer': {
            from: { backgroundPosition: '100% 0' },
            to: { backgroundPosition: '-100% 0' },
          },
        })}
      >
        {step}
      </Typography>
    </Box>
  );
}

function TypingDots() {
  return (
    <Paper
      elevation={0}
      aria-live="polite"
      aria-label="The assistant is typing"
      sx={{
        px: 1.75,
        py: 1.25,
        borderRadius: 1,
        borderTopLeftRadius: 4,
        bgcolor: 'background.paper',
        border: '1px solid',
        borderColor: 'divider',
        display: 'flex',
        gap: 0.6,
        alignItems: 'center',
      }}
    >
      {[0, 1, 2].map((i) => (
        <Box
          key={i}
          sx={{
            width: 6,
            height: 6,
            borderRadius: '50%',
            bgcolor: 'text.disabled',
            animation: 'chat-typing 1.25s ease-in-out infinite',
            animationDelay: `${i * 0.16}s`,
            // Reduced motion still needs to say "working" -- the dots hold a
            // steady mid-opacity rather than disappearing entirely.
            '@media (prefers-reduced-motion: reduce)': { animation: 'none', opacity: 0.55 },
            '@keyframes chat-typing': {
              '0%, 60%, 100%': { opacity: 0.25, transform: 'translateY(0)' },
              '30%': { opacity: 0.9, transform: 'translateY(-3px)' },
            },
          }}
        />
      ))}
    </Paper>
  );
}
