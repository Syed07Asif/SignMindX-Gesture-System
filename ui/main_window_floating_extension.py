    def _setup_floating_widget_signals(self):
        """Connect detection signals to floating widget."""
        # Connect detection engine signals
        self.detection_engine.gesture_triggered.connect(self.floating_widget.set_last_gesture)
        self.detection_engine.confidence_updated.connect(self.floating_widget.set_confidence)
        self.detection_engine.state_changed.connect(self._on_detection_state_changed)
        
        # Connect context updates
        self.context_timer.timeout.connect(self._update_floating_widget_context)
    
    @Slot(str)
    def _on_detection_state_changed(self, state):
        """Handle detection state changes for floating widget."""
        self.floating_widget.set_detecting(state != "STOPPED")
    
    def _update_floating_widget_context(self):
        """Update floating widget context periodically."""
        if not self.detection_engine.training_mode:
            app_name = self.context_resolver.get_active_app()
            self.floating_widget.set_context(app_name)