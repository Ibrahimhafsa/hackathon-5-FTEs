'use client';

import React, { useState } from 'react';

/**
 * Premium Navbar Component
 * Glassmorphic navigation with gradient branding
 */
export default function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <nav style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      zIndex: 1000,
      background: 'linear-gradient(180deg, rgba(15, 12, 41, 0.8) 0%, rgba(15, 12, 41, 0.4) 100%)',
      borderBottom: '1px solid rgba(124, 58, 237, 0.2)',
      backdropFilter: 'blur(10px)',
      WebkitBackdropFilter: 'blur(10px)'
    }}>
      <div style={{
        maxWidth: '1400px',
        margin: '0 auto',
        padding: '1rem 2rem',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center'
      }}>
        {/* Logo */}
        <div style={{
          fontSize: '1.5rem',
          fontWeight: 800,
          background: 'linear-gradient(135deg, #7C3AED 0%, #22D3EE 100%)',
          WebkitBackgroundClip: 'text',
          WebkitTextFillColor: 'transparent',
          letterSpacing: '-1px'
        }}>
          ✨ TechCorp Support
        </div>

        {/* Desktop Navigation */}
        <ul style={{
          display: 'flex',
          gap: '2rem',
          listStyle: 'none',
          margin: 0,
          padding: 0
        }}>
          <li>
            <a href="#support" style={{
              color: '#E0E7FF',
              fontWeight: 500,
              textDecoration: 'none',
              transition: 'color 0.3s ease'
            }}>
              Get Support
            </a>
          </li>
          <li>
            <a href="#channels" style={{
              color: '#E0E7FF',
              fontWeight: 500,
              textDecoration: 'none',
              transition: 'color 0.3s ease'
            }}>
              Channels
            </a>
          </li>
          <li>
            <a href="#status" style={{
              color: '#E0E7FF',
              fontWeight: 500,
              textDecoration: 'none',
              transition: 'color 0.3s ease'
            }}>
              Check Status
            </a>
          </li>
          <li>
            <a href="#faq" style={{
              color: '#E0E7FF',
              fontWeight: 500,
              textDecoration: 'none',
              transition: 'color 0.3s ease'
            }}>
              FAQ
            </a>
          </li>
        </ul>

        {/* Mobile Menu Toggle */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          style={{
            display: 'none',
            background: 'none',
            border: 'none',
            color: '#E0E7FF',
            fontSize: '1.5rem',
            cursor: 'pointer'
          }}
        >
          ☰
        </button>
      </div>
    </nav>
  );
}
