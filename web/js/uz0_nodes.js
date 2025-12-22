/**
 * uz0/comfy Web Extension
 *
 * Provides purple color theming and UI enhancements for uz0 nodes
 */

import { app } from "../../scripts/app.js";

// Purple color scheme for uz0 nodes
const UZ0_COLORS = {
    primary: "#9B59B6",      // Main purple
    secondary: "#8E44AD",    // Darker purple
    background: "#7D3C98",   // Even darker purple
    accent: "#BB8FCE",       // Light purple accent
    text: "#FFFFFF",         // White text
    text_secondary: "#ECF0F1", // Light gray text
};

// Category patterns that should use uz0 colors
const UZ0_CATEGORIES = [
    "uz0/API Image",
    "uz0/API Chat",
    "uz0/"
];

// Enhanced UI features
const UI_ENHANCEMENTS = {
    // Add visual indicators for different node types
    addTypeIndicators: true,
    // Add tooltips for better UX
    addTooltips: true,
    // Add custom styling for inputs
    styleInputs: true,
    // Add visual feedback for operations
    addOperationIndicators: true,
};

app.registerExtension({
    name: "uz0.comfy",

    async beforeRegisterNodeDef(nodeType, nodeData, app) {
        // Check if this is an uz0 node
        if (UZ0_CATEGORIES.some(cat => nodeData.category?.startsWith(cat))) {

            // Store original properties
            const onNodeCreated = nodeType.prototype.onNodeCreated;
            const onExecuted = nodeType.prototype.onExecuted;

            // Override node creation
            nodeType.prototype.onNodeCreated = function() {
                // Call original onNodeCreated
                onNodeCreated?.apply(this, arguments);

                // Apply purple color scheme
                this.color = UZ0_COLORS.primary;
                this.bgcolor = UZ0_COLORS.background;

                // Add custom styling and features
                this._applyUZ0Styling();

                // Add type indicator based on category
                if (UI_ENHANCEMENTS.addTypeIndicators) {
                    this._addTypeIndicator();
                }

                // Add tooltips for better UX
                if (UI_ENHANCEMENTS.addTooltips) {
                    this._addTooltips();
                }
            };

            // Override execution handler for visual feedback
            if (UI_ENHANCEMENTS.addOperationIndicators) {
                nodeType.prototype.onExecuted = function(message) {
                    // Call original onExecuted
                    const result = onExecuted?.apply(this, arguments);

                    // Add execution feedback
                    this._addExecutionFeedback(message);

                    return result;
                };
            }

            // Add custom methods to node prototype
            this._addNodeMethods(nodeType);
        }
    },

    // Helper methods added to node prototype
    _addNodeMethods(nodeType) {
        // Apply custom styling
        nodeType.prototype._applyUZ0Styling = function() {
            // Add custom class for CSS targeting
            if (this.constructor?.name) {
                this.constructor._uz0Name = `uz0_${this.constructor.name}`;

                // Apply CSS classes to the DOM element
                if (this.domElement) {
                    this.domElement.classList.add('uz0_node');
                    this.domElement.classList.add(this.constructor._uz0Name);
                }
            }

            // Style specific inputs if enhancement is enabled
            if (UI_ENHANCEMENTS.styleInputs) {
                this._styleSpecialInputs();
            }
        };

        // Add type indicator (badge/icon)
        nodeType.prototype._addTypeIndicator = function() {
            const category = this.type.split('_')[1] || '';
            let icon = '🔧'; // Default icon

            if (category.toLowerCase().includes('image')) {
                icon = '🎨';
            } else if (category.toLowerCase().includes('chat')) {
                icon = '💬';
            } else if (category.toLowerCase().includes('nano') || category.toLowerCase().includes('banana')) {
                icon = '🍌';
            } else if (category.toLowerCase().includes('gpt')) {
                icon = '🤖';
            } else if (category.toLowerCase().includes('gemini')) {
                icon = '✨';
            } else if (category.toLowerCase().includes('glm')) {
                icon = '🔥';
            } else if (category.toLowerCase().includes('cogview')) {
                icon = '🎭';
            } else if (category.toLowerCase().includes('imagen')) {
                icon = '🖼️';
            }

            // Store icon for potential display
            this._uz0_icon = icon;
        };

        // Add helpful tooltips
        nodeType.prototype._addTooltips = function() {
            // This would be implemented based on ComfyUI's tooltip system
            // For now, we'll store tooltip data
            this._uz0_tooltips = {
                api_key: "You can also set API keys via environment variables",
                system_prompt: "Optional context or style guidance for the AI",
                user_prompt: "Your main request or instruction",
            };
        };

        // Style special inputs
        nodeType.prototype._styleSpecialInputs = function() {
            // Special styling for API keys and sensitive inputs
            const inputs = this.inputs || [];
            inputs.forEach(input => {
                if (input.name && input.name.toLowerCase().includes('key')) {
                    input._uz0_sensitive = true;
                }
            });
        };

        // Add execution feedback
        nodeType.prototype._addExecutionFeedback = function(message) {
            // Store execution result for UI feedback
            this._uz0_last_result = message;

            // Visual feedback implementation would go here
            // This could include temporary color changes, status indicators, etc.
        };

        // Get node metadata
        nodeType.prototype.getUZ0Metadata = function() {
            return {
                icon: this._uz0_icon,
                tooltips: this._uz0_tooltips,
                last_result: this._uz0_last_result,
                category: this.constructor?.name || 'unknown',
            };
        };
    },

    // Register custom styles
    async setup() {
        // Inject custom CSS for uz0 nodes
        const style = document.createElement('style');
        style.textContent = `
            /* uz0 Node Custom Styles */
            .uz0_node {
                border-radius: 8px;
                box-shadow: 0 2px 8px rgba(155, 89, 182, 0.3);
            }

            /* API key input styling */
            .uz0_node .input[data-name*="key"] {
                font-family: monospace;
                background: rgba(0, 0, 0, 0.1);
            }

            /* Prompt text areas */
            .uz0_node .input[data-name*="prompt"] textarea {
                font-family: 'Courier New', monospace;
                line-height: 1.4;
            }

            /* System prompt styling */
            .uz0_node .input[data-name="system_prompt"] {
                opacity: 0.8;
                border-left: 3px solid ${UZ0_COLORS.accent};
            }

            /* Hover effects */
            .uz0_node:hover {
                filter: brightness(1.1);
                transition: filter 0.2s ease;
            }

            /* Execution feedback */
            .uz0_node.executing {
                animation: pulse 1.5s infinite;
            }

            @keyframes pulse {
                0% { opacity: 1; }
                50% { opacity: 0.7; }
                100% { opacity: 1; }
            }

            /* Success state */
            .uz0_node.success {
                box-shadow: 0 0 20px rgba(46, 204, 113, 0.5);
            }

            /* Error state */
            .uz0_node.error {
                box-shadow: 0 0 20px rgba(231, 76, 60, 0.5);
            }

            /* Custom badge for uz0 nodes */
            .uz0_badge {
                position: absolute;
                top: 2px;
                right: 2px;
                background: ${UZ0_COLORS.secondary};
                color: ${UZ0_COLORS.text};
                padding: 2px 6px;
                border-radius: 3px;
                font-size: 10px;
                font-weight: bold;
                z-index: 10;
                pointer-events: none;
            }

            /* Connection line styling */
            .uz0_node .socket-output {
                border-color: ${UZ0_COLORS.accent};
            }

            /* Special styling for different node types */
            .uz0_image_node {
                border: 2px solid ${UZ0_COLORS.accent};
            }

            .uz0_chat_node {
                border: 2px solid ${UZ0_COLORS.secondary};
            }
        `;

        // Add CSS to document
        if (document.head) {
            document.head.appendChild(style);
        }
    }
});

// Export colors for potential use by other extensions
window.UZ0_COLORS = UZ0_COLORS;