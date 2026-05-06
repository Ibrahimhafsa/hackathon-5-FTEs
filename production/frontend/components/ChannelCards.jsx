'use client';

import React from 'react';

/**
 * Premium Channel Selection Cards
 * Three glowing glassmorphic cards with hover animations
 */
export default function ChannelCards({ onSelectChannel }) {
  const channels = [
    {
      id: 'email',
      icon: '📧',
      title: 'Email',
      description: 'Send us a detailed message. Perfect for comprehensive issues.'
    },
    {
      id: 'whatsapp',
      icon: '💚',
      title: 'WhatsApp',
      description: 'Quick, conversational support. Get instant acknowledgment.'
    },
    {
      id: 'web_form',
      icon: '🌐',
      title: 'Web Form',
      description: 'Structured support request with real-time tracking.'
    }
  ];

  return (
    <section style={{
      maxWidth: '1400px',
      margin: '6rem auto',
      padding: '0 2rem'
    }}>
      {/* Section Title */}
      <div style={{ textAlign: 'center', marginBottom: '4rem' }}>
        <h2 style={{
          fontSize: '2.5rem',
          marginBottom: '1.5rem',
          background: 'linear-gradient(135deg, #FFFFFF 0%, #22D3EE 100%)',
          WebkitBackgroundClip: 'text',
          WebkitTextFillColor: 'transparent'
        }}>
          Choose Your Preferred Channel
        </h2>
        <p style={{
          color: '#E0E7FF',
          fontSize: '1.125rem',
          margin: 0
        }}>
          Connect with us wherever you're most comfortable
        </p>
      </div>

      {/* Channel Cards Grid */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
        gap: '2rem'
      }}>
        {channels.map(channel => (
          <div
            key={channel.id}
            onClick={() => onSelectChannel(channel.id)}
            style={{
              background: 'rgba(255, 255, 255, 0.05)',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              borderRadius: '20px',
              padding: '2rem',
              cursor: 'pointer',
              transition: 'all 0.4s cubic-bezier(0.4, 0, 0.2, 1)',
              textAlign: 'center',
              backdropFilter: 'blur(10px)'
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = 'rgba(255, 255, 255, 0.08)';
              e.currentTarget.style.borderColor = 'rgba(124, 58, 237, 0.3)';
              e.currentTarget.style.boxShadow = '0 8px 32px rgba(124, 58, 237, 0.15), inset 0 0 20px rgba(255, 255, 255, 0.05)';
              e.currentTarget.style.transform = 'translateY(-4px)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = 'rgba(255, 255, 255, 0.05)';
              e.currentTarget.style.borderColor = 'rgba(255, 255, 255, 0.1)';
              e.currentTarget.style.boxShadow = 'none';
              e.currentTarget.style.transform = 'translateY(0)';
            }}
          >
            <div style={{
              fontSize: '3rem',
              marginBottom: '1rem',
              filter: 'drop-shadow(0 0 10px rgba(124, 58, 237, 0.3))',
              transition: 'all 0.3s ease'
            }}>
              {channel.icon}
            </div>

            <h3 style={{
              fontSize: '1.5rem',
              marginBottom: '0.75rem',
              color: '#FFFFFF',
              fontWeight: 700
            }}>
              {channel.title}
            </h3>

            <p style={{
              color: '#A3A3A3',
              marginBottom: '1rem',
              lineHeight: 1.6
            }}>
              {channel.description}
            </p>

            <span style={{
              color: '#22D3EE',
              fontSize: '0.875rem',
              fontWeight: 500,
              display: 'inline-block'
            }}>
              Select Channel →
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
