'use client';

import React, { useState } from 'react';
import { CheckCircle, AlertCircle, Loader, Copy } from 'lucide-react';

export default function SupportForm() {
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [ticketId, setTicketId] = useState('');
  const [estimatedResponse, setEstimatedResponse] = useState('');
  const [copiedId, setCopiedId] = useState(false);
  const [apiError, setApiError] = useState('');

  const [formData, setFormData] = useState({
    // Step 1: Contact Info
    name: '',
    email: '',
    company: '',
    // Step 2: Issue Details
    subject: '',
    issue_type: 'bug_report',
    priority: 'medium',
    description: ''
  });

  const [errors, setErrors] = useState({});

  // Email validation
  const validateEmail = (email) => {
    const regex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return regex.test(email);
  };

  // Validate step 1: Contact Info
  const validateStep1 = () => {
    const newErrors = {};

    if (!formData.name.trim()) {
      newErrors.name = 'Name is required';
    }

    if (!formData.email.trim()) {
      newErrors.email = 'Email is required';
    } else if (!validateEmail(formData.email)) {
      newErrors.email = 'Invalid email address';
    }

    if (!formData.company.trim()) {
      newErrors.company = 'Company is required';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // Validate step 2: Issue Details
  const validateStep2 = () => {
    const newErrors = {};

    if (!formData.subject.trim()) {
      newErrors.subject = 'Subject is required';
    }

    if (!formData.description.trim()) {
      newErrors.description = 'Description is required';
    } else if (formData.description.trim().length < 10) {
      newErrors.description = 'Description must be at least 10 characters';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // Handle input change
  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));

    // Clear error for this field when user starts typing
    if (errors[name]) {
      setErrors(prev => ({
        ...prev,
        [name]: ''
      }));
    }
  };

  // Handle next (Step 1 → Step 2)
  const handleNext = () => {
    if (validateStep1()) {
      setErrors({});
      setStep(2);
      setApiError('');
    }
  };

  // Handle back (Step 2 → Step 1)
  const handleBack = () => {
    setStep(1);
    setErrors({});
    setApiError('');
  };

  // Handle submit
  const handleSubmit = async () => {
    if (!validateStep2()) {
      return;
    }

    setLoading(true);
    setApiError('');

    try {
      const response = await fetch('/api/forms/support', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          customer_name: formData.name,
          customer_email: formData.email,
          company: formData.company,
          subject: formData.subject,
          issue_type: formData.issue_type,
          priority: formData.priority,
          description: formData.description,
          channel: 'web_form'
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || 'Failed to submit support request');
      }

      // Success
      setTicketId(data.ticket_id || 'TKT-' + Date.now());
      setEstimatedResponse(data.estimated_response || '24 hours');
      setSubmitted(true);
      setFormData({
        name: '',
        email: '',
        company: '',
        subject: '',
        issue_type: 'bug_report',
        priority: 'medium',
        description: ''
      });
    } catch (error) {
      setApiError(error.message || 'An error occurred. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  // Copy ticket ID to clipboard
  const copyTicketId = async () => {
    try {
      await navigator.clipboard.writeText(ticketId);
      setCopiedId(true);
      setTimeout(() => setCopiedId(false), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
    }
  };

  // Reset form for another request
  const submitAnother = () => {
    setStep(1);
    setSubmitted(false);
    setTicketId('');
    setEstimatedResponse('');
    setApiError('');
    setErrors({});
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 flex items-center justify-center p-4 py-12">
      <div className="w-full max-w-md">
        {/* Success Screen */}
        {submitted ? (
          <div className="bg-white rounded-2xl shadow-2xl p-8 text-center animate-fadeIn">
            <div className="flex justify-center mb-6">
              <div className="bg-emerald-50 rounded-full p-4">
                <CheckCircle className="w-12 h-12 text-emerald-600" />
              </div>
            </div>

            <h2 className="text-2xl font-bold text-slate-900 mb-2">
              Request Submitted!
            </h2>
            <p className="text-slate-600 mb-8">
              Thank you for contacting our support team.
            </p>

            {/* Ticket ID */}
            <div className="bg-slate-50 rounded-lg p-4 mb-6">
              <p className="text-sm text-slate-600 mb-2">Your Ticket ID</p>
              <div className="flex items-center justify-between bg-white border border-slate-200 rounded-lg p-3">
                <span className="font-mono font-semibold text-slate-900">
                  {ticketId}
                </span>
                <button
                  onClick={copyTicketId}
                  className="text-slate-600 hover:text-slate-900 transition-colors"
                  title="Copy ticket ID"
                >
                  {copiedId ? (
                    <span className="text-xs text-emerald-600 font-medium">Copied!</span>
                  ) : (
                    <Copy className="w-5 h-5" />
                  )}
                </button>
              </div>
            </div>

            {/* Estimated Response Time */}
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-6">
              <p className="text-sm text-slate-600 mb-1">Estimated Response Time</p>
              <p className="text-lg font-semibold text-blue-600">
                Within {estimatedResponse}
              </p>
            </div>

            {/* Next Steps */}
            <div className="text-left bg-slate-50 rounded-lg p-4 mb-6">
              <p className="text-sm font-semibold text-slate-900 mb-3">Next Steps</p>
              <ul className="space-y-2 text-sm text-slate-600">
                <li className="flex items-start">
                  <span className="text-emerald-600 mr-3">✓</span>
                  <span>We've received your request</span>
                </li>
                <li className="flex items-start">
                  <span className="text-emerald-600 mr-3">✓</span>
                  <span>Our team will review it shortly</span>
                </li>
                <li className="flex items-start">
                  <span className="text-emerald-600 mr-3">✓</span>
                  <span>You'll receive updates via email</span>
                </li>
              </ul>
            </div>

            {/* Action Button */}
            <button
              onClick={submitAnother}
              className="w-full bg-slate-900 hover:bg-slate-800 text-white font-semibold py-3 rounded-lg transition-colors duration-200"
            >
              Submit Another Request
            </button>
          </div>
        ) : (
          <div className="bg-white rounded-2xl shadow-2xl p-8">
            {/* Header */}
            <div className="mb-8">
              <h1 className="text-3xl font-bold text-slate-900 mb-2">
                Support Request
              </h1>
              <p className="text-slate-600">
                Step {step} of 2
              </p>
              <div className="mt-4 flex gap-2">
                <div
                  className={`h-1 flex-1 rounded-full transition-colors ${
                    step >= 1 ? 'bg-slate-900' : 'bg-slate-200'
                  }`}
                />
                <div
                  className={`h-1 flex-1 rounded-full transition-colors ${
                    step >= 2 ? 'bg-slate-900' : 'bg-slate-200'
                  }`}
                />
              </div>
            </div>

            {/* API Error Alert */}
            {apiError && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6 flex gap-3">
                <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
                <p className="text-sm text-red-800">{apiError}</p>
              </div>
            )}

            {/* Step 1: Contact Info */}
            {step === 1 && (
              <div className="space-y-5">
                {/* Name */}
                <div>
                  <label className="block text-sm font-semibold text-slate-900 mb-2">
                    Full Name *
                  </label>
                  <input
                    type="text"
                    name="name"
                    value={formData.name}
                    onChange={handleInputChange}
                    placeholder="John Doe"
                    className={`w-full px-4 py-3 rounded-lg border transition-colors ${
                      errors.name
                        ? 'border-red-500 bg-red-50 focus:ring-red-500'
                        : 'border-slate-200 focus:border-slate-900 focus:ring-slate-900'
                    } focus:outline-none focus:ring-2`}
                  />
                  {errors.name && (
                    <p className="text-sm text-red-600 mt-1">{errors.name}</p>
                  )}
                </div>

                {/* Email */}
                <div>
                  <label className="block text-sm font-semibold text-slate-900 mb-2">
                    Email Address *
                  </label>
                  <input
                    type="email"
                    name="email"
                    value={formData.email}
                    onChange={handleInputChange}
                    placeholder="john@company.com"
                    className={`w-full px-4 py-3 rounded-lg border transition-colors ${
                      errors.email
                        ? 'border-red-500 bg-red-50 focus:ring-red-500'
                        : 'border-slate-200 focus:border-slate-900 focus:ring-slate-900'
                    } focus:outline-none focus:ring-2`}
                  />
                  {errors.email && (
                    <p className="text-sm text-red-600 mt-1">{errors.email}</p>
                  )}
                </div>

                {/* Company */}
                <div>
                  <label className="block text-sm font-semibold text-slate-900 mb-2">
                    Company *
                  </label>
                  <input
                    type="text"
                    name="company"
                    value={formData.company}
                    onChange={handleInputChange}
                    placeholder="Your Company"
                    className={`w-full px-4 py-3 rounded-lg border transition-colors ${
                      errors.company
                        ? 'border-red-500 bg-red-50 focus:ring-red-500'
                        : 'border-slate-200 focus:border-slate-900 focus:ring-slate-900'
                    } focus:outline-none focus:ring-2`}
                  />
                  {errors.company && (
                    <p className="text-sm text-red-600 mt-1">{errors.company}</p>
                  )}
                </div>

                {/* Next Button */}
                <button
                  onClick={handleNext}
                  className="w-full bg-slate-900 hover:bg-slate-800 text-white font-semibold py-3 rounded-lg transition-colors duration-200 mt-8"
                >
                  Continue
                </button>
              </div>
            )}

            {/* Step 2: Issue Details */}
            {step === 2 && (
              <div className="space-y-5">
                {/* Subject */}
                <div>
                  <label className="block text-sm font-semibold text-slate-900 mb-2">
                    Subject *
                  </label>
                  <input
                    type="text"
                    name="subject"
                    value={formData.subject}
                    onChange={handleInputChange}
                    placeholder="Brief description of your issue"
                    className={`w-full px-4 py-3 rounded-lg border transition-colors ${
                      errors.subject
                        ? 'border-red-500 bg-red-50 focus:ring-red-500'
                        : 'border-slate-200 focus:border-slate-900 focus:ring-slate-900'
                    } focus:outline-none focus:ring-2`}
                  />
                  {errors.subject && (
                    <p className="text-sm text-red-600 mt-1">{errors.subject}</p>
                  )}
                </div>

                {/* Issue Type */}
                <div>
                  <label className="block text-sm font-semibold text-slate-900 mb-2">
                    Issue Type
                  </label>
                  <select
                    name="issue_type"
                    value={formData.issue_type}
                    onChange={handleInputChange}
                    className="w-full px-4 py-3 rounded-lg border border-slate-200 focus:border-slate-900 focus:ring-2 focus:ring-slate-900 focus:outline-none transition-colors"
                  >
                    <option value="bug_report">Bug Report</option>
                    <option value="how_to_question">How-To Question</option>
                    <option value="feature_request">Feature Request</option>
                    <option value="billing_issue">Billing Issue</option>
                    <option value="security_issue">Security Issue</option>
                    <option value="general_inquiry">General Inquiry</option>
                  </select>
                </div>

                {/* Priority */}
                <div>
                  <label className="block text-sm font-semibold text-slate-900 mb-2">
                    Priority
                  </label>
                  <select
                    name="priority"
                    value={formData.priority}
                    onChange={handleInputChange}
                    className="w-full px-4 py-3 rounded-lg border border-slate-200 focus:border-slate-900 focus:ring-2 focus:ring-slate-900 focus:outline-none transition-colors"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>

                {/* Description */}
                <div>
                  <label className="block text-sm font-semibold text-slate-900 mb-2">
                    Description *
                  </label>
                  <textarea
                    name="description"
                    value={formData.description}
                    onChange={handleInputChange}
                    placeholder="Please provide as much detail as possible..."
                    rows="5"
                    className={`w-full px-4 py-3 rounded-lg border transition-colors resize-none ${
                      errors.description
                        ? 'border-red-500 bg-red-50 focus:ring-red-500'
                        : 'border-slate-200 focus:border-slate-900 focus:ring-slate-900'
                    } focus:outline-none focus:ring-2`}
                  />
                  {errors.description && (
                    <p className="text-sm text-red-600 mt-1">{errors.description}</p>
                  )}
                </div>

                {/* Buttons */}
                <div className="flex gap-3 mt-8">
                  <button
                    onClick={handleBack}
                    disabled={loading}
                    className="flex-1 border border-slate-300 hover:bg-slate-50 text-slate-900 font-semibold py-3 rounded-lg transition-colors duration-200 disabled:opacity-50"
                  >
                    Back
                  </button>
                  <button
                    onClick={handleSubmit}
                    disabled={loading}
                    className="flex-1 bg-slate-900 hover:bg-slate-800 text-white font-semibold py-3 rounded-lg transition-colors duration-200 disabled:opacity-50 flex items-center justify-center gap-2"
                  >
                    {loading ? (
                      <>
                        <Loader className="w-4 h-4 animate-spin" />
                        <span>Submitting...</span>
                      </>
                    ) : (
                      'Submit Request'
                    )}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
