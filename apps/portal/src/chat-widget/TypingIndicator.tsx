import { useSyncExternalStore } from 'react';
import { Box, Paper, Typography } from '@wso2/oxygen-ui';
import { subscribeToTurnStep, turnStep } from '../api/chatClient';
import { ChatAvatar } from './ChatAvatar';

/** The assistant is composing a reply.
 *
 * Shown in the same bubble the reply will occupy, so the answer appears where
 * the customer is already looking. This app's turns are slow -- a question can
 * involve a token exchange, a consent check and two bank calls -- and without
 * it the panel looks like it dropped the message.
 */
export function TypingIndicator() {
  // What the assistant is doing right now, when the agent reports it: each
  // tool it calls, by the tool's own title. Its steps, not its reasoning.
  const step = useSyncExternalStore(subscribeToTurnStep, turnStep);
  return (
    <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1 }}>
      <ChatAvatar role="assistant" />
      <Paper
        elevation={0}
        aria-live="polite"
        aria-label={step ? `The assistant is working: ${step}` : 'The assistant is typing'}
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
        {/* What it is doing, then the dots: the step reads as the subject and
            the dots as "still at it", so no ellipsis on the text. */}
        {step && (
          <Typography variant="body2" color="text.secondary" sx={{ mr: 0.5 }}>
            {step}
          </Typography>
        )}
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
    </Box>
  );
}
