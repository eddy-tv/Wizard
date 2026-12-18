# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

# Python modules
from PyQt6 import QtWidgets, QtCore, QtGui
import logging

# Wizard modules
from wizard.core import assets
from wizard.vars import ressources

# Wizard gui modules
from wizard.gui import gui_utils

logger = logging.getLogger(__name__)


class render_settings_widget(QtWidgets.QDialog):
    def __init__(self, work_env_id, parent=None):
        super(render_settings_widget, self).__init__()

        self.setWindowIcon(QtGui.QIcon(ressources._wizard_ico_))
        self.setWindowTitle(f"Wizard - Render settings")

        self.work_env_id = work_env_id

        self.build_ui()
        self.get_frames()
        self.fill_ui()
        self.connect_functions()
        self.refresh()

    def apply(self):
        self.frange = [self.inrollframe_spinBox.value(
        ), self.outrollframe_spinBox.value()]
        self.render_type = self.render_type_combo.currentText()
        self.deadline = self.deadline_checkbox.isChecked()
        self.comment = self.comment_textEdit.toPlainText()
        self.accept()

    def get_frames(self):
        asset_row = assets.get_asset_data_from_work_env_id(self.work_env_id)
        self.preroll = asset_row['preroll']
        self.postroll = asset_row['postroll']

    def connect_functions(self):
        self.inframe_spinBox.valueChanged.connect(self.refresh)
        self.outframe_spinBox.valueChanged.connect(self.refresh)
        self.rolls_checkbox.stateChanged.connect(self.refresh)
        self.render_button.clicked.connect(self.apply)
        self.reject_button.clicked.connect(self.reject)

    def fill_ui(self):
        self.stage_icon_label.setPixmap(QtGui.QIcon(
            ressources._stage_icons_dic_['rendering']).pixmap(22))
        asset_row = assets.get_asset_data_from_work_env_id(self.work_env_id)
        self.inframe_spinBox.setValue(asset_row['inframe'])
        self.outframe_spinBox.setValue(asset_row['outframe'])

    def refresh(self):
        inrollframe = self.inframe_spinBox.value()
        outrollframe = self.outframe_spinBox.value()
        if self.rolls_checkbox.isChecked():
            inrollframe = inrollframe-self.preroll
            outrollframe = outrollframe+self.postroll
        self.inrollframe_spinBox.setValue(inrollframe)
        self.outrollframe_spinBox.setValue(outrollframe)

    def build_ui(self):
        self.setMinimumWidth(400)
        self.main_layout = QtWidgets.QVBoxLayout()
        self.main_layout.setSpacing(12)
        self.setLayout(self.main_layout)

        self.header_widget = QtWidgets.QWidget()
        self.header_widget.setObjectName('transparent_widget')
        self.header_layout = QtWidgets.QHBoxLayout()
        self.header_layout.setContentsMargins(0, 0, 0, 0)
        self.header_layout.setSpacing(8)
        self.header_widget.setLayout(self.header_layout)
        self.main_layout.addWidget(self.header_widget)

        self.stage_icon_label = QtWidgets.QLabel()
        self.header_layout.addWidget(self.stage_icon_label)

        self.header_text = QtWidgets.QLabel("Please set the render settings")
        self.header_layout.addWidget(self.header_text)

        self.header_layout.addSpacerItem(QtWidgets.QSpacerItem(
            0, 0, QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed))

        # Render type section

        self.render_type_label = QtWidgets.QLabel('Render type')
        self.render_type_label.setObjectName('gray_label')
        self.main_layout.addWidget(self.render_type_label)

        self.render_type_combo = gui_utils.QComboBox()
        self.render_type_combo.addItems(['HD', 'LD', 'FML'])
        self.main_layout.addWidget(self.render_type_combo)

        # Frame range section

        self.frame_range_label = QtWidgets.QLabel('Frame range')
        self.frame_range_label.setObjectName('gray_label')
        self.main_layout.addWidget(self.frame_range_label)

        self.rolls_checkbox = QtWidgets.QCheckBox(
            'Render with prerolls and postrolls')
        self.rolls_checkbox.setObjectName('transparent_widget')
        self.main_layout.addWidget(self.rolls_checkbox)

        self.range_widget = QtWidgets.QWidget()
        self.range_widget.setObjectName('transparent_widget')
        self.range_layout = QtWidgets.QHBoxLayout()
        self.range_layout.setContentsMargins(0, 0, 0, 0)
        self.range_layout.setSpacing(8)
        self.range_widget.setLayout(self.range_layout)
        self.main_layout.addWidget(self.range_widget)

        self.inrollframe_spinBox = QtWidgets.QSpinBox()
        self.inrollframe_spinBox.setEnabled(False)
        self.inrollframe_spinBox.setObjectName('gray_label')
        self.inrollframe_spinBox.setRange(-1000000, 1000000)
        self.inrollframe_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.range_layout.addWidget(self.inrollframe_spinBox)

        self.inframe_spinBox = QtWidgets.QSpinBox()
        self.inframe_spinBox.setRange(-1000000, 1000000)
        self.inframe_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.range_layout.addWidget(self.inframe_spinBox)

        self.outframe_spinBox = QtWidgets.QSpinBox()
        self.outframe_spinBox.setRange(-1000000, 1000000)
        self.outframe_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.range_layout.addWidget(self.outframe_spinBox)

        self.outrollframe_spinBox = QtWidgets.QSpinBox()
        self.outrollframe_spinBox.setEnabled(False)
        self.outrollframe_spinBox.setObjectName('gray_label')
        self.outrollframe_spinBox.setRange(-1000000, 1000000)
        self.outrollframe_spinBox.setButtonSymbols(
            QtWidgets.QSpinBox.ButtonSymbols.NoButtons)
        self.range_layout.addWidget(self.outrollframe_spinBox)

        # Deadline section

        self.deadline_label = QtWidgets.QLabel('Deadline')
        self.deadline_label.setObjectName('gray_label')
        self.main_layout.addWidget(self.deadline_label)

        self.deadline_checkbox = QtWidgets.QCheckBox('Submit to deadline')
        self.deadline_checkbox.setObjectName('transparent_widget')
        self.main_layout.addWidget(self.deadline_checkbox)

        # Comment section

        self.comment_textEdit = QtWidgets.QTextEdit('')
        self.comment_textEdit.setPlaceholderText("Your comment")
        self.main_layout.addWidget(self.comment_textEdit)

        # Buttons sections

        self.buttons_widget = QtWidgets.QWidget()
        self.buttons_widget.setObjectName('transparent_widget')
        self.buttons_layout = QtWidgets.QHBoxLayout()
        self.buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.buttons_layout.setSpacing(4)
        self.buttons_widget.setLayout(self.buttons_layout)
        self.main_layout.addWidget(self.buttons_widget)

        self.buttons_layout.addSpacerItem(QtWidgets.QSpacerItem(
            0, 0, QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed))

        self.reject_button = QtWidgets.QPushButton('Cancel')
        self.reject_button.setDefault(False)
        self.reject_button.setAutoDefault(False)
        self.buttons_layout.addWidget(self.reject_button)

        self.render_button = QtWidgets.QPushButton('Render')
        self.render_button.setObjectName('blue_button')
        self.render_button.setDefault(True)
        self.render_button.setAutoDefault(True)
        self.buttons_layout.addWidget(self.render_button)
